from typing import Literal

from pydantic import BaseModel, Field, field_validator

DISCLAIMER = ("General animal-care information from the PAWRESQ knowledge base, not veterinary advice. "
              "It cannot diagnose or prescribe. For an injured or unwell animal, contact a veterinarian "
              "or rescue organisation.")


class ChatRequest(BaseModel):
    question: str = Field(min_length=3, max_length=1000, examples=["What should I do if I find an injured dog?"])
    animal_type: Literal["dog", "cat", "bird"] | None = Field(
        None, description="Optional: prefer documents about this animal (general documents are always included)")

    @field_validator("question", mode="before")
    @classmethod
    def strip_text(cls, v):
        return " ".join(v.split()) if isinstance(v, str) else v


class SourceRef(BaseModel):
    ref: int = Field(description="The number used in the answer, e.g. [1]")
    title: str
    source: str = Field(description="Document file name in knowledge_base/")
    section: str
    category: str
    animal_type: str
    excerpt: str
    score: float = Field(description="Similarity of the passage to the question (0-1)")


class ChatResponse(BaseModel):
    answer: str
    mode: Literal["generated", "retrieval_only", "no_information"] = Field(
        description="generated: written by the LLM from the sources. retrieval_only: the LLM was "
                    "unavailable, so the relevant passages are returned. no_information: nothing relevant found")
    urgent: bool = Field(description="The question mentions signs of an emergency: show a 'contact a vet "
                                     "now / report an emergency' prompt")
    safety_notes: list[str]
    sources: list[SourceRef]
    disclaimer: str = DISCLAIMER


class KnowledgeSource(BaseModel):
    source: str
    title: str
    category: str
    animal_type: str
    chunks: int


class SourcesResponse(BaseModel):
    available: bool
    total_chunks: int
    documents: list[KnowledgeSource]
