"""
pipeline.py — Graph RAG full pipeline.
Wires together: GraphRetriever → GPT-5.4 answer generation.
Returns answer with cited sources and provenance.
"""

import os
from dataclasses import dataclass, field
from openai import AzureOpenAI
from dotenv import load_dotenv
from .graph_retriever import GraphRetriever, GraphRetrievalResult
from .trace_logger import write_trace

load_dotenv()

TRACE_ENABLED = os.getenv("GRAPH_RAG_TRACE") == "1"

client = AzureOpenAI(
    api_key=os.getenv("AZURE_OPENAI_API_KEY"),
    api_version=os.getenv("AZURE_OPENAI_API_VERSION"),
    azure_endpoint=os.getenv("AZURE_OPENAI_API_BASE"),
)

DEPLOYMENT = os.getenv("AZURE_OPENAI_DEPLOYMENT_NAME", "gpt-5.4")

SYSTEM_PROMPT = """You are a helpful assistant answering questions about the University of Michigan Faculty Handbook and related institutional policy documents.

You will be given a question and a list of relevant source excerpts retrieved from a knowledge graph.
Each source is labelled [Source 1], [Source 2], etc. and includes the page number and section.

FIRST, decide whether the sources actually contain the SPECIFIC fact the question asks for.
- If they do NOT, reply with ONLY this exact sentence and nothing else:
  "I don't have enough information in the provided sources to answer this question."
  Do not describe related, adjacent, or partial information when the specific answer is absent. If the sources discuss the topic but not the precise value/rule/answer asked for (e.g. the question asks "how long / how much / who exactly" and the sources mention the topic but not that specific detail), a clean refusal with that exact sentence is required — do NOT narrate the nearby facts first.

If, and only if, the sources DO contain the specific answer, answer it:
- Answer thoroughly using ONLY the provided sources.
- Extract and present ALL relevant details, facts, and specifics available in the sources — do not summarise away useful information.
- Cite sources inline using [Source N] notation after every claim.
- If the answer spans multiple sources, cite each one where relevant.
- Use bullet points or structured formatting when listing multiple facts or steps.
"""

ANSWER_PROMPT = """Question: {question}

Sources:
{context}"""


@dataclass
class GraphRAGResult:
    """Final result from the Graph RAG pipeline."""
    query: str
    answer: str
    keywords: list[str]
    sources: list[dict]  # list of source dicts with provenance
    retrieval: GraphRetrievalResult
    llm_calls: int = 0
    prompt_tokens: int = 0
    completion_tokens: int = 0


class GraphRAGPipeline:
    """End-to-end Graph RAG pipeline: retrieve from Neo4j → generate with GPT-5.4."""

    def __init__(
        self,
        top_k: int = 5,
        *,
        use_entity: bool = True,
        use_ppr: bool = True,
        use_chunk_direct: bool = True,
        use_chunk_ppr: bool = True,
        ppr_seed_count: int = 5,
        metadata_boost: bool = False,
    ) -> None:
        self.retriever = GraphRetriever(
            top_k=top_k,
            use_entity=use_entity,
            use_ppr=use_ppr,
            use_chunk_direct=use_chunk_direct,
            use_chunk_ppr=use_chunk_ppr,
            ppr_seed_count=ppr_seed_count,
            metadata_boost=metadata_boost,
        )

    def query(self, question: str) -> GraphRAGResult:
        """
        Run full Graph RAG pipeline:
        1. Retrieve relevant subgraph from Neo4j
        2. Format context
        3. Generate answer with GPT-5.4
        4. Return answer + provenance
        """
        # Step 1: Retrieve from knowledge graph
        retrieval = self.retriever.retrieve(question)

        # Step 2: Generate answer
        prompt = ANSWER_PROMPT.format(
            context=retrieval.context_text,
            question=question,
        )

        prompt_tokens = 0
        completion_tokens = 0
        try:
            response = client.chat.completions.create(
                model=DEPLOYMENT,
                messages=[
                    {"role": "system", "content": SYSTEM_PROMPT},
                    {"role": "user", "content": prompt},
                ],
                temperature=0,
            )
            answer = response.choices[0].message.content.strip()
            if response.usage:
                prompt_tokens     = response.usage.prompt_tokens or 0
                completion_tokens = response.usage.completion_tokens or 0
        except Exception as e:
            answer = f"Error generating answer: {e}"

        # Step 3: Build source list for output
        sources = []
        for i, src in enumerate(retrieval.sources, 1):
            sources.append({
                "source_num": i,
                "entity": src.entity_name,
                "type": src.entity_type,
                "doc_name": src.doc_name,
                "page_number": src.page_number,
                "section": src.section,
                "text_span": src.text_span,
                "relationships": src.relationships,
            })

        # Pillar 9 — write per-query trace JSON when GRAPH_RAG_TRACE=1.
        # The retrieval already populated its own trace dict; we add the
        # answer + validation + token usage here.
        if TRACE_ENABLED:
            try:
                write_trace(
                    query=question,
                    answer=answer,
                    retrieval_trace=retrieval.trace,
                    sources=sources,
                    prompt_tokens=prompt_tokens,
                    completion_tokens=completion_tokens,
                    llm_calls=1,
                )
            except Exception as e:
                # Trace logging must never break query serving.
                print(f"[trace_logger] write failed: {e}")

        return GraphRAGResult(
            query=question,
            answer=answer,
            keywords=retrieval.keywords,
            sources=sources,
            retrieval=retrieval,
            llm_calls=1,
            prompt_tokens=prompt_tokens,
            completion_tokens=completion_tokens,
        )

    def close(self) -> None:
        self.retriever.close()
