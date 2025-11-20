# Release Notes Automation

Generate professional release notes from Git commits using LLM classification and human review.

## Quick Start

### 1. Install Dependencies

```bash
pip install -r requirements.txt
```

### 2. Configure API Keys

Copy `.env.example` to `.env` and add your credentials:

```bash
# For Neural Concept evaluators:
OPENAI_BASE_URL=https://ai-gateway.neuralconcept.com/
OPENAI_API_KEY=<your-assignment-key>
OPENAI_MODEL=azure-oai-gpt-4.1

# GitHub token (create at https://github.com/settings/tokens)
GITHUB_TOKEN=<your-github-token>
```

### 3. Run

```bash
python main.py --repo getlago/lago --from-ref v1.33.0 --to-ref v1.34.0
```

## Usage

### Basic Command

```bash
python main.py --repo OWNER/REPO --from-ref START --to-ref END
```

### With Options

```bash
# Skip interactive review
python main.py --repo getlago/lago --from-ref v1.0.0 --to-ref v1.1.0 --skip-review

# Generate MkDocs site
python main.py --repo getlago/lago --from-ref v1.0.0 --to-ref v1.1.0 --mkdocs

# Translate to French
python main.py --repo getlago/lago --from-ref v1.0.0 --to-ref v1.1.0 --translate fr
```

## Output

- **Markdown:** `output/RELEASE_NOTES.md`
- **JSON:** `output/release_notes.json`
- **MkDocs Site:** `site/` (if `--mkdocs` flag used)

## Interactive Review

During review, you can:

- **✓ Approve:** Keep as-is
- **✎ Edit:** Modify title/description
- **↻ Recategorize:** Change category (feature/bug fix)
- **✗ Remove:** Exclude from release notes
- **⚠ Request Info:** Flag for author clarification
- **○ Skip:** Decide later

## Workflow

```
1. Harvest → Fetch commits from GitHub
2. Filter  → Remove merge commits, CI changes, etc.
3. Classify → LLM categorizes (feature/bug fix/internal)
4. Review  → Human approval and edits
5. Publish → Generate markdown and JSON
```

## Requirements

- Python 3.11+
- GitHub Personal Access Token
- OpenAI API key (or Neural Concept gateway access)

## Troubleshooting

**"No commits found"**
- Check that refs exist: `git ls-remote https://github.com/owner/repo`

**"Invalid API key"**
- Verify `OPENAI_API_KEY` in `.env`
- Check `OPENAI_BASE_URL` is set correctly

**"MkDocs not installed"**
- Run: `pip install mkdocs mkdocs-material`

## Project Structure

```
├── main.py              # CLI entry point
├── foundation/          # Core models and config
├── integrations/        # GitHub & LLM clients
├── pipeline/            # Harvest, filter, classify, review, publish
└── output/              # Generated release notes
```

## Examples

**Production release:**
```bash
python main.py --repo getlago/lago --from-ref v1.33.0 --to-ref v1.34.0 --mkdocs
```

**Quick patch notes:**
```bash
python main.py --repo getlago/lago --from-ref HEAD~5 --to-ref HEAD --skip-review
```

**Translated release:**
```bash
python main.py --repo getlago/lago --from-ref v1.0.0 --to-ref v2.0.0 --translate es
```

---

**Built for Neural Concept Home Assessment**
