import argparse
import ast
import csv
import sys
from pathlib import Path

from sqlalchemy import delete, func, inspect, select, text

from app.database import Base, Session_local, engine
from app.models import Problem, ProblemTopics, Topic


REQUIRED_COLUMNS = {"difficulty", "frontendQuestionId", "paidOnly", "title", "titleSlug", "topicTags"}


def parse_topics(raw_value: str, line_number: int) -> list[str]:
    if not raw_value.strip():
        return []

    try:
        value = ast.literal_eval(raw_value)
    except (SyntaxError, ValueError) as exc:
        raise ValueError(f"Line {line_number}: invalid topicTags value") from exc

    if isinstance(value, str):
        value = [value]
    if not isinstance(value, (list, tuple)):
        raise ValueError(f"Line {line_number}: topicTags must be a list or string")

    topics = []
    for item in value:
        if not isinstance(item, str) or not item.strip():
            raise ValueError(f"Line {line_number}: topicTags contains an invalid item")
        topics.append(item.strip())
    return topics


def is_true(value: str) -> bool:
    return value.strip().lower() in {"true", "1", "yes"}


def import_problems(csv_path: Path) -> tuple[int, int, int]:
    if not csv_path.is_file():
        raise FileNotFoundError(f"CSV file not found: {csv_path}")

    Base.metadata.create_all(bind=engine)
    with engine.begin() as connection:
        problem_columns = {
            column["name"]
            for column in inspect(connection).get_columns("problems")
        }
        if "external_url" not in problem_columns:
            connection.execute(
                text(
                    "ALTER TABLE problems "
                    "ADD COLUMN external_url VARCHAR(200) NOT NULL DEFAULT ''"
                )
            )

    inserted = 0
    updated = 0
    skipped_paid = 0

    with csv_path.open("r", encoding="utf-8-sig", newline="") as csv_file:
        reader = csv.DictReader(csv_file)
        available_columns = set(reader.fieldnames or [])
        missing_columns = REQUIRED_COLUMNS - available_columns
        if missing_columns:
            names = ", ".join(sorted(missing_columns))
            raise ValueError(f"CSV is missing required columns: {names}")

        with Session_local.begin() as db:
            problems_by_title = {
                problem.title: problem
                for problem in db.scalars(select(Problem)).all()
            }
            topics_by_name = {
                topic.name: topic
                for topic in db.scalars(select(Topic)).all()
            }
            next_link_id = (
                db.scalar(select(func.coalesce(func.max(ProblemTopics.id), 0))) or 0
            ) + 1

            for line_number, row in enumerate(reader, start=2):
                if is_true(row.get("paidOnly", "")):
                    skipped_paid += 1
                    continue

                title = (row.get("title") or "").strip()
                slug = (row.get("titleSlug") or "").strip()
                difficulty = (row.get("difficulty") or "").strip().title()
                if not title or not slug:
                    raise ValueError(f"Line {line_number}: title and titleSlug are required")
                if difficulty not in {"Easy", "Medium", "Hard"}:
                    raise ValueError(f"Line {line_number}: unsupported difficulty {difficulty!r}")

                problem_topics = parse_topics(row.get("topicTags") or "", line_number)
                problem = problems_by_title.get(title)
                if problem is None:
                    problem = Problem(
                        title=title,
                        difficulty=difficulty,
                        external_url=f"https://leetcode.com/problems/{slug}/",
                        is_solved=False,
                    )
                    db.add(problem)
                    db.flush()
                    problems_by_title[title] = problem
                    inserted += 1
                else:
                    problem.difficulty = difficulty
                    problem.external_url = f"https://leetcode.com/problems/{slug}/"
                    updated += 1

                db.execute(
                    delete(ProblemTopics).where(
                        ProblemTopics.problem_id == problem.id
                    )
                )

                for topic_name in problem_topics:
                    topic = topics_by_name.get(topic_name)
                    if topic is None:
                        topic = Topic(name=topic_name)
                        db.add(topic)
                        db.flush()
                        topics_by_name[topic_name] = topic

                    db.add(
                        ProblemTopics(
                            id=next_link_id,
                            problem_id=problem.id,
                            topic_id=topic.id,
                        )
                    )
                    next_link_id += 1

            # Keep a PostgreSQL-generated id sequence aligned after explicitly
            # assigning link IDs, if this database has such a sequence.
            sequence_name = db.scalar(
                text("SELECT pg_get_serial_sequence('problem_topics', 'id')")
            )
            if sequence_name:
                db.execute(
                    text(
                        """
                        SELECT setval(
                            pg_get_serial_sequence('problem_topics', 'id'),
                            COALESCE(MAX(id), 1),
                            COUNT(*) > 0
                        )
                        FROM problem_topics
                        """
                    )
                )

    return inserted, updated, skipped_paid


def main() -> int:
    parser = argparse.ArgumentParser(
        description=(
            "Seed the problem catalog from a locally downloaded LeetCode metadata CSV. "
            "Paid-only entries are skipped; problem statements are not imported."
        )
    )
    parser.add_argument("csv_path", type=Path, help="Path to the CSV file")
    args = parser.parse_args()

    try:
        inserted, updated, skipped_paid = import_problems(args.csv_path)
    except (FileNotFoundError, ValueError) as exc:
        print(f"Seed failed: {exc}", file=sys.stderr)
        return 1

    print(
        "Seed complete: "
        f"{inserted} problems inserted, "
        f"{updated} problems updated, "
        f"{skipped_paid} paid-only problems skipped."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

