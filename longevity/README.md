# Longevity: Understand How You Age

A three-screen health dashboard in Streamlit with custom CSS. All numbers are a demo profile.

```bash
cd longevity
../.venv/bin/streamlit run app.py     # or: pip install -r requirements.txt && streamlit run app.py
```

| Nav item | Screen |
|---|---|
| Home | Age analysis: actual vs biological age, energy ring, stress bar, dotted longevity potential, today's plan |
| Analytics | Genetics: banner with "Discover Your Potential", five expandable genetic marker cards |
| Activity | Your potential: −9 years headline, interactive petal chart, top recommendations, "Unlock Full Plan" dialog |
| Profile | Connected data sources and notification settings |

Edit `PROFILE`, `GENETICS`, `PETALS` and `RECOMMENDATIONS` at the top of `app.py` to change the data.
