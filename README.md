# Aether Content Toolkit

**A lightweight offline content-planning and preflight toolkit for Instagram creators and social media teams.**

![Python 3.10+](https://img.shields.io/badge/Python-3.10%2B-3776AB)
![Dependencies](https://img.shields.io/badge/dependencies-none-16a34a)
![Runs locally](https://img.shields.io/badge/privacy-local%20only-334155)

Catch editorial issues before a post is ready to publish. The toolkit checks captions and CSV calendars entirely on your computer, without logging in, scraping profiles, requiring API credentials, or making network requests.

**Version 2.0.0:** the new offline toolkit replaces the legacy v1 script. The old command-line flags have been retired; use the commands below.

## What it does

| Tool | Purpose |
| --- | --- |
| Caption check | Count characters, lines and hashtags; flag duplicate tags and configurable editorial budgets. |
| Content calendar | Validate planned times with explicit time zones and find missing fields, duplicate times and repeated captions. |
| Media preflight | Check file extensions, local file existence when requested, and missing image alt text. |
| JSON reports | Return structured findings for your own editorial workflow or CI, without including caption contents. |

## Quick start

Requires Python 3.10 or later. No third-party packages are needed.

```bash
git clone https://github.com/AetherTools-com/instagram-automation-tool.git
cd instagram-automation-tool
python ig_toolkit.py --help
```

On Windows use `py -3` instead of `python` if needed.

### Check a caption

```bash
python ig_toolkit.py caption --text "A new season starts here. #design #design"
python ig_toolkit.py caption --file caption.txt --max-chars 1200 --max-tags 5 --json
```

Defaults (2,200 characters and five hashtags) are configurable editorial budgets, **not a promise about current platform limits**.

### Plan and validate your content

```bash
python ig_toolkit.py init calendar.csv
python ig_toolkit.py check examples/calendar.csv
python ig_toolkit.py check calendar.csv --media-dir ./assets --json
```

Open your generated CSV in a spreadsheet or text editor and add rows.

| Column | Example |
| --- | --- |
| scheduled_at | 2027-01-05T09:00:00+03:00 |
| format | photo, reel or story |
| caption | A caption prepared by your team |
| media | relative/path/photo.jpg |
| alt_text | Description of the photo |

A calendar represents one editorial schedule. Dates must include an offset or `Z`. The optional media directory enables existence checks; otherwise only path/extension checks run. Media contents are not inspected, and the toolkit does not schedule or publish posts. The row number is a logical CSV record number, including the header.

For scripts and CI, use `--json`. Exit codes: `0` completed (warnings may remain), `1` calendar validation errors, `2` invalid input or file error. The `init` command never overwrites an existing file.

## Run tests

```bash
python -m unittest -v
```

## About Aether Tools

This small standalone utility is maintained by [Aether Tools](https://aethertools.com/). If you are interested in our broader desktop workspace and documentation, you can learn more on the [official website](https://aethertools.com/). The toolkit does not require the desktop application or a subscription.

Use only media and content you have permission to publish. This project is independent of Instagram and Meta; it is not an official Meta product. The former network-based script has been retired in favour of local editorial checks. Existing versions remain in Git history.

Found a problem or have a suggestion? [Open an issue](https://github.com/AetherTools-com/instagram-automation-tool/issues).
