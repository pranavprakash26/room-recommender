# Room Furniture Recommender

Upload 2–4 photos of a bedroom or living room, add the room size, budget,
and preferred style, and get 3–6 furniture suggestions that fit the room
and the budget — each with a size, price, and reason.

## Why this design

A photo alone does not give trustworthy measurements, and an empty room
gives few clues about its purpose. So version 1 asks for room type and
dimensions, then splits the work:

1. **Analyze** (`analyze.py`) — turns photos into structured room data.
   The current local version extracts dominant colors with Pillow and
   returns the same JSON shape a vision-model API will return later.
2. **Check fit** (`fit_rules.py`) — deterministic code rejects items
   that are too big for the room (allowing rotation, reserving walking
   clearance) or over budget. An AI model never overrides these rules.
3. **Recommend** (`recommend.py`) — ranks the surviving catalog items by
   style match, budget headroom, footprint, and how essential the
   category is for the room. Selection covers the room's essential
   categories first (bed, nightstand, and dresser in a bedroom;
   primary seating, coffee table, and TV stand in a living room),
   choosing each essential pick so the later essentials stay
   affordable instead of letting one expensive piece eat the budget,
   then fills the remaining slots by score with at most one item per
   category. Every recommendation carries a `ScoreBreakdown` whose
   components sum to the exact score it was ranked by, so the app can
   show why each item ranked where it did.
4. **Show** (`app.py`) — Streamlit interface with photo upload and
   thumbs-up/down feedback.

## Run it

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
streamlit run app.py
```

Settings (paths, photo limits, room/budget bounds, vision provider)
live in `config.py` and are loaded from the environment, falling back
to a local `.env` file — see `.env.example`. Invalid values fail at
startup with the offending variable named. User inputs (room type,
dimensions, budget, style) are validated and normalized by the
`RoomInputs` model in `models.py`, so bad values raise a clear error
instead of silently producing no recommendations.

## Test it

```bash
python -m unittest discover -s tests -v
```

## Project structure

```
room-recommender/
├── app.py              # Streamlit interface
├── config.py           # typed settings from environment / .env
├── models.py           # validated room-input domain model
├── analyze.py          # photos -> structured room description
├── recommend.py        # catalog loading + ranking
├── fit_rules.py        # size and budget hard rules
├── feedback.py         # consent-based rating log for training
├── data/catalog.csv    # 84 furniture items
├── docs/
│   ├── PROJECT_SPEC.md # original project plan
│   └── TRAINING.md     # how the model improves over time
├── tests/
├── .env.example        # vision API settings (copy to .env, never commit)
└── requirements.txt
```

## Roadmap

- [x] Streamlit upload page and room form
- [x] Catalog (84 items) and fit/budget rules
- [x] Rule-based recommendations with reasons
- [x] Consent-based feedback logging
- [ ] Vision-model analysis: existing furniture, windows, doors, style
- [ ] Test on 20 real rooms and fix bad suggestions
- [ ] Deploy publicly
- [ ] Train a ranking model once enough ratings exist (see `docs/TRAINING.md`)

## Training the model over time

Version 1 does not train a custom model. It collects the data a future
model needs: with user consent, each thumbs-up/down is logged with the
structured room features, the item shown, and its rank — never the
photos. After a few thousand ratings, a ranking model (for example
LightGBM) can learn which items people like for which rooms, and it only
replaces the rule-based ranker if it wins on held-out rooms.
See [`docs/TRAINING.md`](docs/TRAINING.md) for the full plan.
