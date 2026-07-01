import csv
import io
import re
import time

import pandas as pd
import requests

INPUT_CSV = "input_sheet.csv"
OUTPUT_CSV = "row_counts.csv"
LEADERBOARD_CSV = "leaderboard.csv"


def extract_export_url(url):
    match = re.search(r"/d/([a-zA-Z0-9-_]+)", str(url))
    if not match:
        return None

    spreadsheet_id = match.group(1)

    gid_match = re.search(r"gid=([0-9]+)", str(url))
    gid = gid_match.group(1) if gid_match else "0"

    return f"https://docs.google.com/spreadsheets/d/{spreadsheet_id}/export?format=csv&gid={gid}"


def validate_and_count_rows(df, name, active_points_registry):
    if df.empty:
        return 0, None, "Rejected: Sheet is completely empty"

    blacklist_pattern = r"https://www\.linkedin\.com/posts/geeksforgeeks-learn-to-"

    df = df.replace(
        to_replace=blacklist_pattern,
        value=pd.NA,
        regex=True,
    )

    df = df.dropna(axis=0, how="all")

    row_count = len(df)

    student_score = None

    for col in df.columns:
        if "point" in str(col).lower() or "score" in str(col).lower():
            valid_scores = df[col].dropna()
            if not valid_scores.empty:
                try:
                    student_score = float(valid_scores.iloc[0])
                except:
                    student_score = valid_scores.iloc[0]
                break

    if student_score is None:
        for val in df.iloc[:2].values.flatten():
            try:
                student_score = float(val)
                break
            except:
                pass

    if student_score is not None:
        if student_score in active_points_registry:
            rival_student = active_points_registry[student_score]
            return (
                0,
                None,
                f"Rejected: Duplicate score ({student_score} pts) matches {rival_student}",
            )

        active_points_registry[student_score] = name

    if row_count > 10000:
        return 0, student_score, "Rejected: Row count abnormally high (>10000)"

    if row_count < 1:
        return 0, student_score, "Rejected: No data rows found"

    return row_count, student_score, None


def process_sheet(url, name, active_points_registry):
    export_url = extract_export_url(url)

    if not export_url:
        return None, None, "Invalid URL Format"

    try:
        headers = {
            "User-Agent": "Mozilla/5.0"
        }

        response = requests.get(
            export_url,
            headers=headers,
            timeout=10,
        )

        if response.status_code == 200:
            df = pd.read_csv(io.StringIO(response.text))

            row_count, score, error = validate_and_count_rows(
                df,
                name,
                active_points_registry,
            )

            if error:
                return None, None, error

            return row_count, score, None

        if response.status_code == 404:
            return None, None, "Sheet Not Found/Restricted"

        return None, None, f"Error (Status {response.status_code})"

    except Exception as e:
        return None, None, f"Failed to parse ({e})"


def main():
    print(f"Reading master input file: {INPUT_CSV}...")

    try:
        master_df = pd.read_csv(INPUT_CSV)
    except Exception as e:
        print(f"Could not read {INPUT_CSV}: {e}")
        return

    results = []
    leaderboard = []

    active_points_registry = {}

    for _, row in master_df.iterrows():
        name = row.get("name") or row.get("Name")
        sheet_link = (
            row.get("sheet link")
            or row.get("Sheet Link")
            or row.get("link")
        )

        if pd.isna(name) or pd.isna(sheet_link):
            continue

        print(f"Evaluating student: {name}")

        row_count, score, error = process_sheet(
            sheet_link,
            name,
            active_points_registry,
        )

        if error:
            results.append(
                {
                    "name": name,
                    "row count": error,
                    "points": "",
                }
            )
        else:
            results.append(
                {
                    "name": name,
                    "row count": row_count,
                    "points": score,
                }
            )

            leaderboard.append(
                {
                    "name": name,
                    "points": score,
                    "row count": row_count,
                }
            )

        time.sleep(1)

    output_df = pd.DataFrame(results)
    output_df.to_csv(OUTPUT_CSV, index=False)

    leaderboard_df = pd.DataFrame(leaderboard)

    if not leaderboard_df.empty:
        leaderboard_df["points"] = pd.to_numeric(
            leaderboard_df["points"],
            errors="coerce",
        )

        leaderboard_df = leaderboard_df.sort_values(
            by=["points", "row count"],
            ascending=[False, False],
        ).reset_index(drop=True)

        leaderboard_df.insert(
            0,
            "rank",
            range(1, len(leaderboard_df) + 1),
        )

    leaderboard_df.to_csv(LEADERBOARD_CSV, index=False)

    print(f"\nResults saved to: {OUTPUT_CSV}")
    print(f"Leaderboard saved to: {LEADERBOARD_CSV}")


if __name__ == "__main__":
    main()