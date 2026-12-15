<p align="center"><img src="docs/logo.png" width="200" alt="DR-37 Lite"></p>

# DR-37 Lite

English | [Deutsch](README.de.md)

## Donate

DR-37 Lite is free. If it is useful to you, I would appreciate a coffee:

[![Buy Me A Coffee](https://cdn.buymeacoffee.com/buttons/default-blue.png)](https://buymeacoffee.com/mike139)

## What it is

DR-37 Lite watches the price and availability of a product page right inside
Home Assistant. You need no extra server and no browser, and it never buys
anything. You enter the address, the integration reads price and stock itself
and creates sensors and events that you can react to with automations.

The bigger counterpart is [DR-37](https://github.com/mike-139/dr37), a separate
service with a web interface, browser-based fetching and automatic purchasing.
DR-37 Lite is the small variant for Home Assistant.

## Please read first

You use DR-37 Lite at your own risk.

There is no warranty and no liability, neither for how it works nor for errors
and their consequences. This also covers wrongly detected prices or
availability and missed or duplicate messages.

Blocks by websites or shops, for example a ban of your IP address because of
too many requests, are entirely your own responsibility. Nobody but you is
liable for that.

You have to check the terms of use of the websites yourself. Many sites
restrict automated requests or forbid them. Check this for every site you add.
Also do not choose intervals that are too short: the smallest value is 1
minute, the default is 60. Below 5 minutes a block becomes much more likely,
and the same goes for many items. If the status shows "Blocked (bot check)",
choose a longer interval. When you add an item, you confirm that you are
responsible for this.

Bot checks are not bypassed. If a page shows a check instead of the product
(CAPTCHA, "Access denied"), the integration reports "Blocked (bot check)" and
changes nothing. That page cannot be watched with DR-37 Lite.

Nothing else is circumvented either: no proxies, no changing addresses, no
solving of CAPTCHAs, no sign-in, no accounts. If a website refuses a request
(for example with HTTP 403 or 429), the integration pauses for that website
and does not try another way. Requests to the same website run one after
another, at least 10 seconds apart. The request uses the User-Agent of an
ordinary browser, so that the page is delivered the way a visitor sees it.
Nothing else is disguised.

DR-37 Lite is an independent project. Names and trademarks belong to their
owners. There is no cooperation with the watched websites or shops and no
endorsement by them.

The integration is meant for private use.

Whether a request is allowed depends on the terms of the website and on the
applicable law. Checking this is the responsibility of the user. Before you add
an item, you therefore confirm that you are responsible for complying with the
terms of the respective website.

## What it can do

When you add an item, you enter the address, a name, the check interval and
optionally a price limit in euros. The page is fetched once, and you see right
away what was found.

Each item becomes a device with these entries:

* Price, with the currency from the page
* Lowest price and highest price since the watching began; the time is in the
  attribute `since`. On the first start after the update, the integration fills
  in the highest price once from the Home Assistant history, as far as anything
  is still stored there.
* Savings in euros and in percent of the current price (limit minus price, so
  positive). They are named "Difference to price limit" and "Difference to price limit
  percent" and exist only while a price limit is set and the price is at or
  below it. If the price is above the limit, they are hidden. Example: limit 30, price 27 gives 3 euros
  and 11.1 percent.
* Photo, if the product page specifies an image
* Available (on or off)
* Source (OK, Blocked (bot check), Not readable, Fetch failed and so on)
* A "Check now" button
* Settings right on the device page: price limit (number field, 0 means no
  limit), check interval (number field) and a switch for showing messages in
  Home Assistant

### Events

The integration fires `dr37_lite_event`; the field `type` tells you what it is
about:

* `price_drop`: the price has dropped
* `new_low`: the price is below the previous lowest price (fires in addition
  to `price_drop`)
* `back_in_stock` and `out_of_stock`: the availability has changed
* `below_limit`: the price limit was reached or undercut, and the item is not
  sold out

The first measurement and times when the page could not be read never fire an
event.

### Notifications

You can have messages sent to you without writing an automation. When you set
it up, or later under *Configure*, choose an existing notification service
under "Notify via", for example your phone (`mobile_app_…`). You can choose
several. A message is sent on a price drop (only without a price limit), when
the price limit is reached, when the item is available again and when it is
sold out. The message contains the title, prices and the address. With
services of the Home Assistant app, tapping the message opens the item page. Leave
the field empty if you only want the events or your own automations.

With "Also show in Notifications" every message also appears in the sidebar
under *Notifications* and stays there until you dismiss it. Only the newest
message per item and type is kept. This also works without a chosen
notification service.

The action `dr37_lite.test_notification` sends an example message through the
services chosen for the item. This lets you test the whole path without waiting
for a price change.

### Price limit

If a price limit is set, the integration no longer reports ordinary price drops
but only when the price reaches or falls below the limit (and the item is not
sold out). "Back in stock" and "sold out" still come through. If the item is
available again and the price is already below the limit, only the message
about the price limit is sent.

The event `below_limit` fires only when the price goes below the limit, and
fires again only after the price has been above the limit in between. The
events for your own automations are still sent for every type, including
`price_drop`. Without a price limit, every price drop is reported.

### Being considerate to websites

Requests to the same website run one after another, at least 10 seconds apart,
even with many items. If a website refuses a request (for example with HTTP
429), the integration does not fetch it again for the length of the pause. The
length follows the website's own information, otherwise it is 30 minutes. The
status then shows "Blocked (bot check)" with the remaining pause.

### Drop window

For a drop that starts at a certain time, you can enter a time window when you
add an item or under *Configure*: start and end (time of day in your local
time) and a shorter interval from 1 to 60 minutes. Without a date the window
applies every day, with a date only on that day. If the end is before the
start, the window runs past midnight.

The page is checked more often only inside the window; afterwards the normal
interval applies again. A check runs right at the start and at the end of the
window. This is much easier on the website than permanently short intervals.
The pause after a refusal also applies inside the window.

### Settings on the device

You change the price limit, the check interval and the display in Home
Assistant right on the device (area "Configuration"). The change takes effect
immediately, without reloading and without an extra request. A new check
interval starts running from the moment of the change. Everything else, that is
notification services and the drop window, is under *Configure*.

### More actions and sensors

* `dr37_lite.check_all` fetches all items right away. You can use the action as
  a button on a dashboard (tap action) or in a script. The pause after a
  refusal stays in effect.
* The diagnostic sensor "Last check" shows when the page was last fetched, even
  if the price has not changed.

## What it cannot do

* It buys nothing, has no shopping cart and signs in to no shop.
* It has no browser. Only what the page includes in its plain HTML counts:
  schema.org data (JSON-LD or Microdata), meta tags and the layouts of some
  common shop systems. Pages that only load prices with JavaScript stay "Not
  readable", pages with a bot check stay "Blocked (bot check)". For those there
  is DR-37 with browser-based fetching.

## Installation

**From Home Assistant 2026.11 (Marketplace):** Open *Settings → Marketplace* and
choose "Add from link". Paste this address, choose the version and install:

`https://github.com/mike-139/dr37-lite`

For custom repository entries the Marketplace requires a GitHub connection.
Afterwards go to *Settings → Devices & services → Add integration* and choose
"DR-37 Lite".

**Older versions (HACS):** In [HACS](https://hacs.xyz) open *Custom
repositories*, enter the same address and choose the category *Integration*.
Then download, restart Home Assistant and add "DR-37 Lite" as above.

Home Assistant 2026.9.0 or newer is required.

## Example: your own automation when the price limit is reached

You only need this if you want more than the built-in notification.

```yaml
automation:
  - alias: Price limit reached
    triggers:
      - trigger: event
        event_type: dr37_lite_event
        event_data:
          type: below_limit
    actions:
      - action: notify.notify
        data:
          title: "{{ trigger.event.data.name }}"
          message: "Now {{ trigger.event.data.price }} {{ trigger.event.data.currency }}"
```

## Security

Only public `https://` addresses are fetched. Redirects are checked one by one,
and addresses in your home network are blocked. What was checked (dependencies,
TLS, checklist) and what was not is described in
[docs/sicherheit.md](docs/sicherheit.md). For reporting a vulnerability see
[SECURITY.md](SECURITY.md).

## License

[GNU AGPL v3 or later](LICENSE)
