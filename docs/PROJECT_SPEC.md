# Room Furniture Recommender: Project Plan

## Goal
A user uploads photos of a room, empty or furnished, and gets suggestions for furniture that suits it and fits in it.

## Version 1 scope
- Input: 2–4 photos, room type, room length and width, budget, preferred style
- Output: 3–6 furniture suggestions, each with a size and a reason
- Rooms: bedroom and living room only
- Not yet: 3D scanning, AR preview, shopping links, custom model training

Asking for room type and size keeps version 1 reliable. A single photo doesn't give trustworthy measurements, and an empty room has few clues about its purpose.

## How it works
1. **Upload:** photos plus a short form.
2. **Analyze:** a vision model lists existing furniture, windows, doors, colors and style.
3. **Recommend:** an AI model proposes furniture from that analysis and the form.
4. **Check fit:** your own code rejects items that are too big for the room or the budget.
5. **Show:** display the suggestions with reasons.

## Tools
| Part | Suggestion |
|---|---|
| Language | Python |
| Interface | Streamlit |
| Analysis and recommendations | A vision-capable AI model through its API (usually paid per use) |
| Furniture catalog | A CSV file you make: name, category, width, depth, price, style, room type |
| Version control | Git and GitHub |

## Folder structure
```
room-recommender/
├── app.py            # Streamlit interface
├── analyze.py        # photos -> room description (JSON)
├── recommend.py      # room description -> suggestions
├── fit_rules.py      # size and budget checks
├── data/catalog.csv
├── tests/
├── .env              # API key (never commit this)
├── .gitignore
└── README.md
```

## Milestones
Each is about a week of part-time work, though your pace may differ.

1. **Setup:** install Python and Git, create the repo, show an uploaded photo in Streamlit.
2. **Analysis:** send the photo to the model and get back structured JSON.
3. **Catalog and rules:** add 50–100 items and write the fit checks.
4. **Recommendations:** have the model choose only from items that pass the checks.
5. **Testing:** try 20 real rooms, note bad suggestions, fix the causes.
6. **Polish:** improve the interface, write the README, deploy.

## Training your own model (version 2)
Don't start here. You need data showing which suggestions are good, and version 1 helps you collect it.

1. Save each room description, the suggestions shown, and the user's thumbs up or down. Ask permission before storing anything about their room.
2. Once you have a few thousand ratings, train a **ranking model** (for example with LightGBM) that scores catalog items for a room.
3. Compare it with version 1 on rooms it hasn't seen. Switch only if it does better.

For detecting objects yourself instead of using an API, look at pretrained models such as YOLO, and datasets such as SUN RGB-D or ADE20K. Check each license before using one, especially for a commercial product.

## Later ideas
- Phone 3D scanning for real measurements (Apple's RoomPlan works on iPhones and iPads with LiDAR, and needs a Swift app)
- Visual preview of furniture in the room
- Links to real products

## Daily commit habit
Commit one small working change at a time:
```
git add .
git commit -m "Add size check for beds"
git push
```

## First tasks
- [ ] Create a GitHub repo called `room-recommender`
- [ ] Add a `.gitignore` containing `.env`
- [ ] Install Streamlit and build the photo upload page
- [ ] Take photos of 5 rooms to test with
