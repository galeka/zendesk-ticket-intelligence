import pandas as pd

from src.processing.clean_text import clean_text
from src.utils.pipeline_io import get_suffix_from_env, build_output_path, resolve_input_path


def main() -> None:
    suffix = get_suffix_from_env()

    input_file = resolve_input_path("zendesk_tickets", suffix, "csv")
    output_file = build_output_path("clean_tickets", suffix, "csv")

    df = pd.read_csv(input_file)

    df["subject"] = df.get("subject", "").fillna("").astype(str)
    df["description"] = df.get("description", "").fillna("").astype(str)
    df["text"] = (df["subject"] + " " + df["description"]).str.strip()
    df["clean_text"] = df["text"].apply(clean_text)

    output_file.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(output_file, index=False, encoding="utf-8-sig")

    print(f"Dataset ready for AI analysis: {output_file}")


if __name__ == "__main__":
    main()
