# AI values quiz

A branching quiz, in the spirit of NeoValues, that maps positions on artificial intelligence across ten topics.

## How it's organized

- `content/` holds everything a respondent sees, in plain text. Edit these files to change questions, answers, ideologies and archetypes. The format is described at the top of `tools/parse.py`.
  - `00-beliefs-trust.txt`: the beliefs and trust sections
  - `01-…` to `10-…`: one file per topic
  - `11-archetypes.txt`: discourse archetypes
  - `12-worldviews.txt`: cross-topic worldviews used for the overall match
- `tools/parse.py` turns the content into `data/quiz.json`.
- `tools/check.py` checks that every reference is valid, that every worldview and archetype can come out on top, and simulates random respondents.
- `tools/build.py` puts the data into `web/template.html` to make the page.

## Rebuilding by hand

```
python tools/parse.py content/*.txt > data/quiz.json
python tools/check.py data/quiz.json
python tools/build.py data/quiz.json web/template.html index.html
```

The GitHub Action in `.github/workflows/check.yml` runs the same three steps on every push and fails if the check finds a problem.

## How results work

1. **Camp.** Archetypes sit inside thirteen umbrellas ("camps"). The result leads with the camp and names a specific archetype only when most of its answers match and it clearly beats its siblings; otherwise it says which two you sit between. Short archetypes are pulled toward zero so they don't win on thin evidence.
2. **Natural opponents.** The camp that most often answers against your firm answers, or none if no camp clearly does.
3. **Labels.** One category label per section (beliefs, trust and the ten topics), in the quiz's own terms, like the NeoValues badges.
4. **Overall worldview.** Ideologies that require several answers from different questions, reported as an exact match or "next closest (k/n)". A worldview resting on transformative AI counts for less if you said it will never arrive.
5. **Named positions and trajectories.** Every answer with a recognized name, and any view you said should change once AI can do most work.

## Short version

The start screen offers a short version. Its questions are listed in `SHORT` in `web/template.html`; edit that list to change it.

## Optional sections

Three sections sit behind a "go deeper?" gate, and each gate controls only its own section:

- `content/08-human-future.txt`: the deep long-term future.
- `content/10a-this-year.txt`: this year's specific fights. These questions name 2026 events, so review and update them each year.
- `content/10b-wider-politics.txt`: politics outside AI. The results compare these answers with the AI answers and note where they break.
