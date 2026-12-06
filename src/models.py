from dataclasses import dataclass, field

@dataclass
class Segment:
    location: str
    text: str
    method: str = "native"
    context: dict = field(default_factory=dict)

@dataclass
class Document:
    filename: str
    segments: list[Segment] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)

@dataclass
class Mention:
    doc: str
    type: str
    text: str
    location: str
    start: int
    end: int
    rule: str
    id: str
    context: dict = field(default_factory=dict)

@dataclass
class Relation:
    subject_id: str
    object_id: str
    role_id: str
    location: str
    evidence: str
    start: int
    end: int
    sources: list[str] = field(default_factory=list)
    relation_type: str = "appointment"
