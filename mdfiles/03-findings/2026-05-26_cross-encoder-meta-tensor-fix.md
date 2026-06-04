---
name: 2026-05-26-cross-encoder-meta-tensor-fix
description: Normal RAG started returning HTTP 500 on every /query because the cross-encoder reranker failed to load — PyTorch 2.11.0 + transformers 5.3.0 default to meta-device init which breaks sentence-transformers' .to(device) chain. Fixed by passing device="cpu" + model_kwargs={"low_cpu_mem_usage": False} to CrossEncoder().
metadata:
  type: finding
---

# Finding: Cross-Encoder Reranker Meta-Tensor Bug Fixed ✅

**Tags**: #engineering-bug #dependency-interop #normal-rag

## Date

2026-05-26

## Symptom

Every Normal RAG `/query` returned **HTTP 500** with FastAPI detail:

```
TypeError: Cannot copy out of meta tensor; no data!
Please use torch.nn.Module.to_empty() instead of torch.nn.Module.to()
when moving module from meta to a different device.
```

Hit on the very first call after the API server started — i.e. when the `_normal_pipeline` lazy-init constructed [Reranker](../../src/normal_rag/reranker.py) which loaded `cross-encoder/ms-marco-MiniLM-L-6-v2` via sentence-transformers' `CrossEncoder(model_name)`.

Graph RAG and PageIndex were unaffected (neither uses the reranker).

## Root cause

The trio:

- **torch** 2.11.0
- **transformers** 5.3.0
- **sentence-transformers** 5.3.0

In transformers 5.x, small models are loaded onto PyTorch's **meta device** (zero-memory weight placeholder) by default, and only materialized when explicitly moved to a real device. The materialization protocol changed: `tensor.to(device)` is no longer valid for meta tensors — you must call `module.to_empty(device=...)` instead, then load weights from the checkpoint into the freshly-allocated module.

sentence-transformers' `CrossEncoder.__init__` is built around the older protocol: load model → `model.to(device)`. With transformers 5.x's meta-device default, that second step blows up.

## Fix

In [src/normal_rag/reranker.py:33–39](../../src/normal_rag/reranker.py#L33-L39), two arguments to `CrossEncoder()` sidestep the meta-device path:

```python
self.model = CrossEncoder(
    model_name,
    device="cpu",                                  # explicit, don't auto-detect
    model_kwargs={"low_cpu_mem_usage": False},     # skip meta-device init
)
```

- `device="cpu"` — passes through to the underlying `model.to("cpu")` call (no behaviour change in itself)
- `model_kwargs={"low_cpu_mem_usage": False}` — passed via sentence-transformers to `AutoModelForSequenceClassification.from_pretrained(..., low_cpu_mem_usage=False)`. This tells transformers to skip the meta-device optimization and load weights into real CPU memory eagerly. The subsequent `.to("cpu")` then works because the tensors already exist on a real device.

Re-tested: first Normal RAG `/query` returns `200` with a valid `QueryResponse` (latency 22 s on first call for model warmup; ~3-4 s on subsequent calls, matching the documented baseline).

## How the bug surfaced

The dep matrix wasn't intentionally bumped — likely a `pip install -U` somewhere (possibly during a fresh-env recreation) pulled in transformers 5.3.0. transformers 4.x doesn't trigger this issue; transformers 5.x does. None of our code changed.

This is reproducible on any environment where:

- `torch>=2.6` (introduced strict meta-tensor error)
- `transformers>=5.0` (default meta-device init)
- `sentence-transformers<6.0` (hasn't been updated to use `to_empty()`)

## Why not pin transformers to 4.x instead?

Considered, but `model_kwargs={"low_cpu_mem_usage": False}` is a one-line surgical fix that:

- Doesn't constrain other dependencies (transformers 5.x is fine for everything else)
- Survives future transformers patches (the flag is stable in the public API)
- Doesn't risk breaking RAGAS / DeBERTa / other transformer-using libs in the project

The pin would have been the heavier hammer.

## Verification

```bash
curl -s -X POST http://localhost:8000/query \
  -H "Content-Type: application/json" \
  -d '{"question": "Which institutional official is responsible for oversight of research?", "mode": "normal", "top_k": 5}'
# → 200, full QueryResponse with 5 sources
```

Also verified end-to-end via the Compare tab — Normal RAG column populates correctly alongside Graph RAG and PageIndex.

## Related

- [src/normal_rag/reranker.py](../../src/normal_rag/reranker.py) — the file with the fix
- [[Cross-Encoder-Reranking]] — concept note on what the reranker does
- [[Normal-RAG-Pipeline]] — pipeline that uses the reranker as its final stage
