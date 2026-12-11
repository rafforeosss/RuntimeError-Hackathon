from pathlib import Path
import pandas as pd

REQUIRED_COLUMNS = {
    "id",
    "title",
    "text",
    "source_url",
    "last_updated",
    "language"
}


def load_knowledge_base(csv_path):

    path = Path(csv_path)

    if not path.exists():
        raise FileNotFoundError(
            f"Knowledge base not found: {path}"
        )

    df = pd.read_csv(
        path,
        dtype=str,
        keep_default_na=False,
        encoding="utf-8-sig"
    )

    missing = REQUIRED_COLUMNS - set(df.columns)

    if missing:
        raise ValueError(
            f"Missing columns: {missing}"
        )

    for column in REQUIRED_COLUMNS:
        df[column] = df[column].astype(str).str.strip()

    df = df[
        (df["id"] != "") &
        (df["text"] != "")
    ].copy()

    df = df.drop_duplicates(
        subset=["id"],
        keep="last"
    )

    if df.empty:
        raise ValueError("Knowledge base is empty.")

    return df.reset_index(drop=True)