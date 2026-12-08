from __future__ import annotations

import re
from typing import Literal, Union
from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

AUDIO_FILENAME_RE = re.compile(r"^[a-z0-9_-]{1,60}\.mp3$")
VALID_CHOICES = ("A", "B", "C", "D")


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=False)


class SourceMeta(StrictModel):
    origin: Literal["own", "campus", "open_license", "ai_generated", "user_import"]


class ChoicesModel(StrictModel):
    A: str = Field(min_length=1)
    B: str = Field(min_length=1)
    C: str = Field(min_length=1)
    D: str = Field(min_length=1)


class StructureItem(StrictModel):
    id: str = Field(min_length=1)
    format: Literal["structure"]
    stem: str = Field(min_length=1)
    choices: ChoicesModel
    answer: Literal["A", "B", "C", "D"] | None = None
    explanation: str | None = None

    @field_validator("stem")
    @classmethod
    def check_blank(cls, v: str) -> str:
        blanks = re.findall(r"_{3,}", v)
        if len(blanks) != 1:
            raise ValueError("soal structure harus memiliki tepat satu penanda bagian kosong (____)")
        return v


class WrittenExpressionSegment(StrictModel):
    text: str = Field(min_length=1)
    key: Literal["A", "B", "C", "D"] | None = None

    @model_validator(mode="after")
    def validate_segment_spacing(self) -> "WrittenExpressionSegment":
        if self.key is not None:
            if self.text != self.text.strip():
                raise ValueError(
                    f"segmen berkunci '{self.key}' tidak boleh memiliki spasi di awal atau akhir teks"
                )
        return self


class WrittenExpressionItem(StrictModel):
    id: str = Field(min_length=1)
    format: Literal["written_expression"]
    segments: list[WrittenExpressionSegment] = Field(min_length=4)
    answer: Literal["A", "B", "C", "D"] | None = None
    explanation: str | None = None

    @model_validator(mode="after")
    def validate_keys(self) -> "WrittenExpressionItem":
        keys = [seg.key for seg in self.segments if seg.key is not None]
        if len(keys) != 4 or set(keys) != {"A", "B", "C", "D"}:
            raise ValueError("written_expression harus memiliki tepat 4 segmen berkunci A, B, C, dan D")
        return self


SWEItem = Union[StructureItem, WrittenExpressionItem]


class StructureWrittenExpressionSection(StrictModel):
    type: Literal["structure_written_expression"]
    items: list[SWEItem] = Field(min_length=1)


class ReadingPassage(StrictModel):
    id: str = Field(min_length=1)
    title: str | None = None
    paragraphs: list[list[str]] = Field(min_length=1)

    @field_validator("paragraphs")
    @classmethod
    def validate_paragraphs_non_empty(cls, v: list[list[str]]) -> list[list[str]]:
        for idx, para in enumerate(v):
            if not para:
                raise ValueError(f"paragraf ke-{idx + 1} tidak boleh kosong")
        return v


class ReadingItem(StrictModel):
    id: str = Field(min_length=1)
    passage_id: str = Field(min_length=1)
    question: str = Field(min_length=1)
    choices: ChoicesModel
    answer: Literal["A", "B", "C", "D"] | None = None
    explanation: str | None = None


class ReadingSection(StrictModel):
    type: Literal["reading"]
    passages: list[ReadingPassage] = Field(min_length=1)
    items: list[ReadingItem] = Field(min_length=1)


class ListeningTurn(StrictModel):
    speaker: Literal["man", "woman", "narrator"]
    text: str = Field(min_length=1)


class ListeningScript(StrictModel):
    id: str = Field(min_length=1)
    audio: str = Field(min_length=1)
    turns: list[ListeningTurn] = Field(min_length=1)

    @field_validator("audio")
    @classmethod
    def validate_audio_name(cls, v: str) -> str:
        if not AUDIO_FILENAME_RE.match(v):
            raise ValueError(
                "nama berkas audio tidak valid; hanya huruf kecil, angka, '_', '-', dan diakhiri .mp3 (maks 60 karakter)"
            )
        return v


class ListeningItem(StrictModel):
    id: str = Field(min_length=1)
    script_id: str = Field(min_length=1)
    question_audio: str | None = None
    question: str = Field(min_length=1)
    choices: ChoicesModel
    answer: Literal["A", "B", "C", "D"] | None = None
    explanation: str | None = None

    @field_validator("question_audio")
    @classmethod
    def validate_question_audio_name(cls, v: str | None) -> str | None:
        if v is None or v == "":
            return None
        if not AUDIO_FILENAME_RE.match(v):
            raise ValueError(
                "nama berkas question_audio tidak valid; harus berpola ^[a-z0-9_-]{1,60}\\.mp3$"
            )
        return v


class ListeningPart(StrictModel):
    format: Literal["short_conversation", "long_conversation", "talk"]
    scripts: list[ListeningScript] = Field(min_length=1)
    items: list[ListeningItem] = Field(min_length=1)

    @model_validator(mode="after")
    def validate_listening_part_rules(self) -> "ListeningPart":
        script_map: dict[str, ListeningScript] = {}
        for sc in self.scripts:
            script_map[sc.id] = sc
            if self.format == "short_conversation":
                if len(sc.turns) != 2:
                    raise ValueError(
                        f"naskah '{sc.id}' (short_conversation) harus memiliki tepat 2 giliran bicara"
                    )
            elif self.format == "long_conversation":
                if len(sc.turns) < 4:
                    raise ValueError(
                        f"naskah '{sc.id}' (long_conversation) harus memiliki minimal 4 giliran bicara"
                    )
                for i in range(1, len(sc.turns)):
                    if sc.turns[i].speaker == sc.turns[i - 1].speaker:
                        raise ValueError(
                            f"naskah '{sc.id}' (long_conversation) harus memiliki pembicara yang bergantian"
                        )
            elif self.format == "talk":
                speakers = {t.speaker for t in sc.turns}
                if len(speakers) != 1:
                    raise ValueError(
                        f"naskah '{sc.id}' (talk) hanya boleh dibawakan oleh satu pembicara"
                    )

        items_per_script: dict[str, int] = {sc.id: 0 for sc in self.scripts}
        for it in self.items:
            if it.script_id not in script_map:
                raise ValueError(
                    f"soal '{it.id}' merujuk script_id '{it.script_id}' yang tidak ditemukan di bagian ini"
                )
            items_per_script[it.script_id] += 1
            if self.format in ("long_conversation", "talk") and not it.question_audio:
                raise ValueError(
                    f"soal '{it.id}' pada format '{self.format}' wajib mencantumkan question_audio"
                )

        if self.format == "short_conversation":
            for sc_id, count in items_per_script.items():
                if count != 1:
                    raise ValueError(
                        f"naskah '{sc_id}' pada short_conversation harus memiliki tepat 1 soal (ditemukan {count})"
                    )
        return self


class ListeningSection(StrictModel):
    type: Literal["listening"]
    parts: list[ListeningPart] = Field(min_length=1)


SectionUnion = Union[StructureWrittenExpressionSection, ReadingSection, ListeningSection]


class QuestionSetDocument(StrictModel):
    schema_version: Literal["1.0"] = "1.0"
    kind: Literal["question_set"] = "question_set"
    title: str = Field(min_length=1)
    source: SourceMeta
    sections: list[SectionUnion] = Field(min_length=1, max_length=3)

    @model_validator(mode="after")
    def validate_document_constraints(self) -> "QuestionSetDocument":
        seen_ids: set[str] = set()
        seen_section_types: set[str] = set()
        total_items = 0

        def register_id(obj_id: str, label: str) -> None:
            if obj_id in seen_ids:
                raise ValueError(f"ID duplikat '{obj_id}' ditemukan pada {label}; seluruh ID harus unik")
            seen_ids.add(obj_id)

        for sec in self.sections:
            if sec.type in seen_section_types:
                raise ValueError(f"bagian '{sec.type}' muncul lebih dari sekali dalam satu set")
            seen_section_types.add(sec.type)

            if sec.type == "structure_written_expression":
                for it in sec.items:
                    register_id(it.id, "soal Structure/Written Expression")
                    total_items += 1
            elif sec.type == "reading":
                passage_ids: set[str] = set()
                for p in sec.passages:
                    register_id(p.id, "teks Reading")
                    passage_ids.add(p.id)
                for it in sec.items:
                    register_id(it.id, "soal Reading")
                    if it.passage_id not in passage_ids:
                        raise ValueError(
                            f"soal Reading '{it.id}' merujuk passage_id '{it.passage_id}' yang tidak ada"
                        )
                    total_items += 1
            elif sec.type == "listening":
                for part in sec.parts:
                    for sc in part.scripts:
                        register_id(sc.id, "naskah Listening")
                    for it in part.items:
                        register_id(it.id, "soal Listening")
                        total_items += 1

        if total_items > 300:
            raise ValueError(f"jumlah total soal ({total_items}) melebihi batas maksimal 300 soal per set")

        return self
