Before you start sorry for my English. It is not my real language.
# Website Health Tracker

A small Flask app I maked for checking if a website is working and how fast is it. You are writing some links and it is telling you the situation, the answering time, and some other things like when the SSL certificate is finishing.

I am still working on it, so some things are missing (look at the bottom).

## How to use it

You need to get Python 3.

```
git clone https://github.com/gkaslan/.git
cd Website-Tracker2
pip install -r requirements.txt
python app.py
```

Then enter to http://127.0.0.1:5000 in your browser. On Windows you can also just click two times on `start.bat`, it prepares everything and open the page for you.

You can also us it from terminal if you only want the simple control:

```
python main.py example.com github.com
```

## What is inside

The site is having three pages.

**Check** (the main page): paste one link for each line. For every one it showed UP, REDIRECT, BLOCKED or DOWN, the status code, how long it taked, and a short explaining of what is that meaning. I separated BLOCKED from DOWN because some sites returned 403 when they are not liking bots, and that is not meaning the site is really broken.

**Performance analysis**: for one link, it measured DNS, TCP connect, TLS handshake, time to first byte and full loading time. It also looked at page size, compression, redirects, caching, HTTPS, security headers and how many days are staying on the SSL certificate. At the finish it gived a point over 100. The point is just my own simple system (good = 1 point, warning = half, bad = 0), so don't take it very serious.

**History**: every control from the main page is saving in `results.csv`. This page showed working percent and answering time for each site, plus the last 20 controls.

## Files

- `main.py` is doing the basic status control and working alone in terminal
- `analyze.py` is doing the performance analysis
- `app.py` is the app
- `start.bat` is the Windows starter

## Things for knowing

- Sites behind Cloudflare or similar can blok the request. The tool just saying it is BLOCKED, it is not trying to pass around it.
- The numbers comed from only one request from my own computer, so they are changing depending on your internet and the hour of the day. They are like a photo, not a real test.
- It sended one request for each control. It is not a load tester and shouldn't using for disturbing sites.
- It is only meaned to working in local for now. Before putting it online I need closing requests to local/private addresses, or someone can using it for looking inside the server's network.

## Still for doing

- checking if a page is having a certain text
- saving a list of loved sites
- automatic controls in every few minutes
- a graphic for answering times
- closing local addresses and putting it somewhere

I counted my time with [Hackatime](https://hackatime.hackclub.com).
