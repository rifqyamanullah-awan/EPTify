"""Aturan bentuk data (model Pydantic) untuk set soal EPTify.

Berkas ini adalah "buku aturan": hanya menjelaskan key apa saja yang ada,
tipenya, dan batasnya. Cara memeriksa dan pesan galat ada di core/validation.py.
"""

import re
from typing import Annotated, Literal

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    field_validator,
    model_validator,
)

KEYS = ("A", "B", "C", "D")
ID_PATTERN = r"^[A-Za-z0-9_-]{1,40}$"
# Nama berkas audio: huruf kecil, angka, _ atau -, berakhiran .mp3.
# Tidak ada "/", "\" atau "..", sehingga tidak mungkin keluar dari folder audio.
AUDIO_PATTERN = r"^[a-z0-9_-]{1,60}\.mp3$"

Letter = Literal["A", "B", "C", "D"]
Id = Annotated[str, Field(pattern=ID_PATTERN)]
AudioName = Annotated[str, Field(pattern=AUDIO_PATTERN)]
Line = Annotated[str, Field(min_length=1, max_length=500)]


class StrictModel(BaseModel):
    """Dasar semua model: key yang tidak dikenal ditolak (menangkap salah ketik)."""

    model_config = ConfigDict(extra="forbid")


class Source(StrictModel):
    origin: Literal["own", "campus", "open_license", "ai_generated", "user_import"]
    title: str | None = Field(default=None, max_length=200)
    license: str | None = Field(default=None, max_length=200)
    url: str | None = Field(default=None, max_length=500)
    notes: str | None = Field(default=None, max_length=1000)

    @field_validator("url")
    @classmethod
    def url_must_be_http(cls, value: str | None) -> str | None:
        # Jika suatu saat UI membuka URL ini, hanya http(s) yang aman.
        if value is not None and not re.match(r"^https?://", value):
            raise ValueError("url harus diawali http:// atau https://")
        return value


class Choices(StrictModel):
    A: str = Field(min_length=1, max_length=200)
    B: str = Field(min_length=1, max_length=200)
    C: str = Field(min_length=1, max_length=200)
    D: str = Field(min_length=1, max_length=200)


class ItemBase(StrictModel):
    id: Id
    answer: Letter | None = None  # None dibolehkan hanya pada draf (lihat final)
    explanation: str | None = Field(default=None, max_length=1500)


# --- Structure & Written Expression ---


class Structure(ItemBase):
    format: Literal["structure"]
    stem: str = Field(min_length=1, max_length=500)
    choices: Choices

    @model_validator(mode="after")
    def has_one_blank(self):
        if len(re.findall(r"_{3,}", self.stem)) != 1:
            raise ValueError("stem harus memuat tepat satu isian (___)")
        return self


class Segment(StrictModel):
    text: str = Field(min_length=1, max_length=300)
    key: Letter | None = None


class WrittenExpression(ItemBase):
    format: Literal["written_expression"]
    segments: list[Segment] = Field(min_length=1)

    @model_validator(mode="after")
    def check_segments(self):
        keys = [s.key for s in self.segments if s.key is not None]
        if keys != list(KEYS):
            raise ValueError("segmen berkunci harus tepat A, B, C, D secara berurutan")
        for s in self.segments:
            if s.key is not None and s.text != s.text.strip():
                raise ValueError(
                    f"segmen {s.key} tidak boleh diawali atau diakhiri spasi; "
                    "letakkan spasi pada segmen tanpa key"
                )
        sentence = "".join(s.text for s in self.segments)
        if sentence != sentence.strip():
            raise ValueError("kalimat tidak boleh diawali atau diakhiri spasi")
        if "  " in sentence:
            raise ValueError("kalimat gabungan memuat spasi ganda")
        return self


QuestionItem = Annotated[Structure | WrittenExpression, Field(discriminator="format")]


class StructureWrittenExpression(StrictModel):
    type: Literal["structure_written_expression"]
    items: list[QuestionItem] = Field(min_length=1)


# --- Reading ---


class Passage(StrictModel):
    id: Id
    title: str | None = Field(default=None, max_length=200)
    # list paragraf -> list baris -> teks baris. Paragraf tidak boleh kosong.
    paragraphs: list[Annotated[list[Line], Field(min_length=1)]] = Field(
        min_length=1, max_length=12
    )

    @model_validator(mode="after")
    def lines_have_no_edge_spaces(self):
        for p_index, paragraph in enumerate(self.paragraphs):
            for l_index, line in enumerate(paragraph):
                if line != line.strip():
                    raise ValueError(
                        f"paragraphs[{p_index}][{l_index}]: baris tidak boleh "
                        "diawali atau diakhiri spasi"
                    )
        return self


class ReadingItem(ItemBase):
    passage_id: Id
    question: str = Field(min_length=1, max_length=500)
    choices: Choices


class Reading(StrictModel):
    type: Literal["reading"]
    passages: list[Passage] = Field(min_length=1)
    items: list[ReadingItem] = Field(min_length=1)


# --- Listening ---


class Turn(StrictModel):
    speaker: Literal["man", "woman", "narrator"]
    text: str = Field(min_length=1, max_length=2000)


class Script(StrictModel):
    id: Id
    audio: AudioName | None = None
    turns: list[Turn] | None = Field(default=None, min_length=1)

    @model_validator(mode="after")
    def has_audio_or_turns(self):
        if not self.audio and not self.turns:
            raise ValueError("naskah harus memiliki audio atau turns")
        return self


class ListeningItem(ItemBase):
    script_id: Id
    question_audio: AudioName | None = None
    question: str = Field(min_length=1, max_length=500)
    choices: Choices


class ListeningPart(StrictModel):
    format: Literal["short_conversation", "long_conversation", "talk"]
    scripts: list[Script] = Field(min_length=1)
    items: list[ListeningItem] = Field(min_length=1)


class Listening(StrictModel):
    type: Literal["listening"]
    parts: list[ListeningPart] = Field(min_length=1)


Section = Annotated[
    StructureWrittenExpression | Reading | Listening,
    Field(discriminator="type"),
]


class QuestionSet(StrictModel):
    schema_version: Literal["1.0"]
    kind: Literal["question_set"]
    title: str = Field(min_length=1, max_length=120)
    source: Source
    sections: list[Section] = Field(min_length=1, max_length=3)
