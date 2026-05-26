from __future__ import annotations

from pathlib import Path

from mabot.models import ContentKind, PostTemplate

ROOT = Path(__file__).resolve().parent.parent

CATALOG_DIRS: dict[ContentKind, str] = {
    "morning": "morning",
    "analysis": "posts",
    "idea": "idea",
}


def scan_templates() -> list[PostTemplate]:
    templates: list[PostTemplate] = []
    for kind, dirname in CATALOG_DIRS.items():
        directory = ROOT / dirname
        if not directory.exists():
            continue
        for index, path in enumerate(sorted(directory.iterdir())):
            if path.suffix.lower() not in {".png", ".jpg", ".jpeg", ".webp"}:
                continue
            templates.append(
                PostTemplate(
                    id=f"{kind}:{path.stem}",
                    kind=kind,
                    title=humanize_title(kind, path.stem),
                    image_path=str(path.relative_to(ROOT)).replace("\\", "/"),
                    order=index,
                    prompt_hint=prompt_hint(kind),
                )
            )
    return templates


def templates_by_kind(kind: ContentKind) -> list[PostTemplate]:
    return [template for template in scan_templates() if template.kind == kind]


def humanize_title(kind: ContentKind, stem: str) -> str:
    prefix = {"morning": "Утренний пост", "analysis": "Разбор рынка", "idea": "Идея"}[kind]
    return f"{prefix} — {stem.replace('_', ' ')}"


def prompt_hint(kind: ContentKind) -> str:
    return {
        "morning": "короткий утренний пост для трейдинг-канала",
        "analysis": "SMC-разбор монеты с контекстом, зонами и планом",
        "idea": "легкий пост, который разбавляет канал и сохраняет трейдинг-контекст",
    }[kind]
