"""
Codewars -> GitHub activity sync.

What this does:
1. Asks Codewars' public API for your completed kata list.
2. Compares it against what we've already logged (tracked in data/completed.json).
3. For every NEW kata, writes a small markdown file into solutions/<kyu>/<slug>.md
   and updates the README table.
4. Commits nothing itself -- the GitHub Actions workflow handles git add/commit/push.

Note on limits: Codewars' public API does not expose your actual solution code,
only metadata (name, slug, date completed, languages used). So this creates a
real, automatic commit log of your progress -- which is what makes the green
squares show up -- but not the code itself. If you want the code too, you'd
paste it in manually from Codewars into the matching file whenever you like;
the file will already exist with the right name.
"""

import json
import os
import sys
import urllib.request
import urllib.error

USERNAME = os.environ.get("CODEWARS_USERNAME", "").strip()
DATA_DIR = "data"
SOLUTIONS_DIR = "solutions"
TRACKED_FILE = os.path.join(DATA_DIR, "completed.json")
README_FILE = "README.md"


def fetch_completed(username):
    """Pull every page of completed challenges from the Codewars public API."""
    all_items = []
    page = 0
    while True:
        url = f"https://www.codewars.com/api/v1/users/{username}/code-challenges/completed?page={page}"
        try:
            with urllib.request.urlopen(url, timeout=20) as resp:
                payload = json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError as e:
            print(f"HTTP error fetching page {page}: {e}")
            break
        except urllib.error.URLError as e:
            print(f"Network error fetching page {page}: {e}")
            break

        items = payload.get("data", [])
        all_items.extend(items)

        total_pages = payload.get("totalPages", 1)
        page += 1
        if page >= total_pages:
            break
    return all_items


def load_tracked():
    if not os.path.exists(TRACKED_FILE):
        return {}
    with open(TRACKED_FILE, "r", encoding="utf-8") as f:
        return json.load(f)


def save_tracked(tracked):
    os.makedirs(DATA_DIR, exist_ok=True)
    with open(TRACKED_FILE, "w", encoding="utf-8") as f:
        json.dump(tracked, f, indent=2, sort_keys=True)


def slugify(name):
    return "".join(c if c.isalnum() or c == "-" else "-" for c in name.lower()).strip("-")


def write_solution_stub(item):
    slug = item.get("slug") or slugify(item.get("name", "unknown"))
    name = item.get("name", slug).strip()
    completed_at = item.get("completedAt", "")
    languages = ", ".join(item.get("completedLanguages", []))
    kata_url = f"https://www.codewars.com/kata/{item.get('id', '')}"

    folder = os.path.join(SOLUTIONS_DIR, "logged")
    os.makedirs(folder, exist_ok=True)
    filepath = os.path.join(folder, f"{slug}.md")

    if os.path.exists(filepath):
        return filepath

    content = f"""# {name}

- Kata link: {kata_url}
- Completed at: {completed_at}
- Language(s): {languages}

<!--
Paste your actual solution code here whenever you get a chance.
This file was auto-created so the slot is ready.
-->
"""
    with open(filepath, "w", encoding="utf-8") as f:
        f.write(content)
    return filepath


def update_readme(tracked):
    count = len(tracked)
    lines = [
        "# Codewars Kata Log",
        "",
        f"Auto-synced from Codewars. **{count}** kata completed so far.",
        "",
        "| Kata | Completed At | Language(s) |",
        "|---|---|---|",
    ]
    # Most recent first
    sorted_items = sorted(
        tracked.values(), key=lambda x: x.get("completedAt", ""), reverse=True
    )
    for item in sorted_items[:50]:  # keep README readable; full history stays in data/completed.json
        name = item.get("name", "").strip()
        completed_at = item.get("completedAt", "")
        languages = ", ".join(item.get("completedLanguages", []))
        kata_url = f"https://www.codewars.com/kata/{item.get('id', '')}"
        lines.append(f"| [{name}]({kata_url}) | {completed_at} | {languages} |")

    with open(README_FILE, "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")


def main():
    if not USERNAME:
        print("ERROR: CODEWARS_USERNAME environment variable is not set.")
        sys.exit(1)

    print(f"Fetching completed kata for '{USERNAME}'...")
    completed = fetch_completed(USERNAME)
    print(f"Found {len(completed)} completed kata on Codewars.")

    tracked = load_tracked()
    new_count = 0

    for item in completed:
        kata_id = item.get("id")
        if not kata_id:
            continue
        if kata_id not in tracked:
            write_solution_stub(item)
            tracked[kata_id] = item
            new_count += 1

    if new_count > 0:
        save_tracked(tracked)
        update_readme(tracked)
        print(f"Added {new_count} new kata entries.")
    else:
        print("No new kata since last run.")

    # Signal to the workflow whether there's anything new (used for commit message)
    with open("sync_result.txt", "w", encoding="utf-8") as f:
        f.write(str(new_count))


if __name__ == "__main__":
    main()
