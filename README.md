Before you start sorry for my English mistakes. It is not my main language.
# Website Health Tracker

A small Flask app I made to check if a website is working and how fast it responds. You can enter some website links, and it shows their status, response time, and other information like when their SSL certificate expires.

I am still working on this project, so some features are missing (you can see them at the bottom).

## How to use it

You need to have Python 3 installed.

```bash
git clone https://github.com/YOUR-USERNAME/YOUR-REPO.git
cd YOUR-REPO
pip install -r requirements.txt
python app.py
```

Then open http://127.0.0.1:5000 in your browser. On Windows, you can also double-click `start.bat`. It prepares everything and opens the page automatically.

You can also use it from the terminal if you only want a simple status check:

```bash
python main.py example.com github.com
```

## What is inside

The website has three pages.

**Check (main page):** Enter one website link per line. For each website, it shows UP, REDIRECT, BLOCKED or DOWN, its status code, response time, and a short explanation of what the result means. I separated BLOCKED from DOWN because some websites return 403 when they don't allow bots. This doesn't always mean that the website is broken.

**Performance analysis:** For one website, it measures DNS, TCP connection, TLS handshake, time to first byte, and full loading time. It also checks page size, compression, redirects, caching, HTTPS, security headers, and how many days are left until the SSL certificate expires. At the end, it gives a score out of 100. The score is based on my own simple system (good = 1 point, warning = half a point, bad = 0), so it shouldn't be taken too seriously.

**History:** Every check from the main page is saved in `results.csv`. This page shows the uptime percentage and average response time for each website, as well as the last 20 checks.

## Files

- `main.py` handles basic website status checks and works independently in the terminal.
- `analyze.py` handles performance analysis.
- `app.py` runs the Flask application.
- `start.bat` is the Windows startup file.

## Things to know

- Websites using Cloudflare or similar services may block the request. The tool only reports BLOCKED and doesn't try to bypass these protections.
- The results come from only one request made from my own computer, so they can change depending on your internet connection and the time of day. They are more like a snapshot than a complete test.
- The tool sends one request for each check. It is not a load tester and shouldn't be used to disturb websites.
- For now, it is only designed to work locally. Before putting it online, I need to block requests to local and private addresses, otherwise someone could use it to access parts of the server's network.

## Still to do

- Check if a page contains specific text.
- Save a list of favorite websites.
- Add automatic checks every few minutes.
- Add a graph for response times.
- Block local addresses and deploy the application somewhere.

I tracked my coding time with [Hackatime](https://hackatime.hackclub.com/)..
