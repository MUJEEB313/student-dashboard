# Student performance dashboard

    .venv/bin/streamlit run app.py --server.address localhost

On another computer, first run `python3 -m venv .venv && .venv/bin/pip install -r requirements.txt`.

- `app.py`: the dashboard
- `data.py`: cleaning rules, chapter names (`CHAPTERS`) and statistics
- `report.py`: Excel and PDF reports
- `data/class11_data.csv`: the sheet shown by default. Replace it, or upload a newer CSV in the sidebar.

## Web version

https://mujeeb313.github.io/student-dashboard/ runs the same app inside the visitor's browser (`index.html`, using stlite).
The first load takes about 20 seconds or more. Pushing to `main` updates it.

This repository and the web version are public, including the students' names and results in `data/`.

## Access

Everyone can view the dashboard and download the PDF reports. The admin login adds uploads, the clean sheet, Excel and
CSV files, and data checks. To change it, run `.venv/bin/python auth.py` and paste the two lines it prints into `auth.py`.
On the public web version the login only hides admin tools; the code and `data/` in this repository stay readable.
