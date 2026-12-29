# Student performance dashboard

    .venv/bin/streamlit run app.py --server.address localhost

On another computer, first run `python3 -m venv .venv && .venv/bin/pip install -r requirements.txt`.

- `app.py`: the dashboard
- `data.py`: cleaning rules, chapter names (`CHAPTERS`) and statistics
- `report.py`: Excel and PDF reports
- `data/class11_data.csv`: the sheet shown by default. Replace it, or upload a newer CSV in the sidebar.

The sheet holds students' names and results. Keep this repository private, and limit who can open the hosted app.

## Hosting on Streamlit Community Cloud

At https://share.streamlit.io choose Create app, then this repository, branch `main`, main file `app.py`.
Under the app's Settings > Sharing, allow only the people who should see it.
