# Training the model over time

## The short version

Do not train a custom model first. Version 1 uses a vision API (later
milestone) plus deterministic fit rules and a transparent ranking
baseline. Its job is to be useful *and* to collect labeled data. A
trained model comes in version 2, only after there is enough feedback
to learn from and a baseline to beat.

## What data to collect (starting now)

With explicit user consent, log one row per rating (`feedback.py`
already does this):

- Room features: type, length, width, budget, preferred style, and
  later the vision model's structured output (existing furniture,
  colors, windows, doors).
- Item features: category, style, size, price, style-match flag.
- Context: the rank/position the item was shown at.
- Label: thumbs up (+1) or thumbs down (-1).

Do **not** store room photos by default. Structured features are enough
for a ranking model and are far less sensitive. If photos are ever
stored for object-detection training, that needs separate, explicit
consent and a retention/deletion policy.

## How much data before training?

- **Hundreds of ratings:** analyze manually. Which categories/styles get
  rejected? Fix catalog gaps and ranking weights by hand.
- **A few thousand ratings across many different rooms:** enough to
  train a first ranking model and compare it honestly with the baseline.
- Quality beats quantity: 2,000 ratings from 200 rooms teach more than
  2,000 ratings from 5 rooms. Watch for one enthusiastic user dominating
  the data.

## What model to train

A **ranking model**, not a chatbot and not an image model. For each
(room, item) pair it predicts how likely the user is to like the item.

- Start simple: logistic regression on the logged features. It is easy
  to explain in interviews and hard to overfit.
- Then try LightGBM (gradient-boosted trees) with a ranking objective
  such as LambdaRank, grouping items by session/room.
- Features: room area, budget, price-to-budget ratio, footprint ratio,
  style match, category, room type, color compatibility (later).

The hard rules in `fit_rules.py` always run first. The model only
reorders items that already fit the room and budget.

## How to know it is actually better

- Split train/test **by room/session**, never by individual rating, so
  the same room cannot leak into both sides.
- Compare against the current rule-based ranker on held-out rooms using
  Precision@k / NDCG@k (are liked items near the top?) and the
  thumbs-up rate.
- Keep a fixed set of ~20 real test rooms with known good/bad
  suggestions as a regression check for every change.
- Ship the model only if it beats the baseline. Otherwise keep
  collecting data.

## Biases to watch

- **Position bias:** items shown first get more clicks. Logging rank
  lets you correct for it; occasionally shuffling lower positions
  (exploration) gives cleaner data.
- **Feedback loops:** the model only learns about items it shows.
  Keep some diversity in recommendations so new items can earn ratings.
- **Catalog bias:** if the catalog has no good bohemian sofas, ratings
  will say "users dislike sofas" when they dislike *those* sofas.

## Retraining cadence

Retrain on a schedule (for example monthly, or every +1,000 ratings),
evaluate on the newest held-out data, and version each model with its
training-data snapshot and metrics. If metrics drop, roll back to the
previous model or the rule-based baseline.

## Optional: training object detection

Replacing the vision API with your own detector (for example YOLO
fine-tuned on SUN RGB-D or ADE20K) is a separate, later project. Check
each dataset/model license before use, especially commercially. It is
not needed for the ranking model above.
