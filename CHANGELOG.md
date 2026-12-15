# Changes

English | [Deutsch](CHANGELOG.de.md)

## 0.3.9

- The interface is now complete in English as well: the confirmation dialog shows "Yes" and "No" for "Available" instead of "ja" and "nein", the device model is "Product page", the confirmation dialog title is "Product found", and the error message of the action `dr37_lite.test_notification` comes from the translations (German and English). The language follows the language setting of Home Assistant.
- Documentation: README, changes, security page and reporting channel are now available in English (main files) and German (files ending in `.de`). The donation section is now at the very top of the README. The text of the release notes now comes from the English changes file.

## 0.3.8

- The switch is now called "Also show in Notifications" (German "Zusätzlich in Benachrichtigungen anzeigen") in the setup dialog, under *Configure* and on the device. Existing items keep their previous entity ID and only the displayed label changes; newly added items get the ID with the new name.

## 0.3.7

- Difference to price limit (euros and percent) is now the savings: price limit minus price, positive, with the percentage based on the current price (limit 1000, price 900 gives 100 euros and 11.1 percent). Both sensors exist only while a price limit is set and the price is at or below it; if the price is above it, they are hidden and reappear as soon as it falls below. Before, they also showed a (negative) value above the limit. If you use the sensors in dashboards or automations: the sign is reversed.

## 0.3.6

- Highest price: on the first start after the update, the highest price is filled in once from the history of the price sensor in Home Assistant (recorder) if it is higher than the one stored so far. Before, the highest price only started with the first check after the update to 0.3.3. The history reaches as far back as Home Assistant keeps it (10 days by default); without a recorder or with an empty history nothing changes. The integration only reads the history.

## 0.3.5

- New sensor **Difference to price limit in percent** (price minus limit, divided by the current price; price 30 and limit 27 gives 10 percent).
- Both difference sensors (euros and percent) now exist only while a price limit is set. If you set the price limit to 0, they are removed; with a new limit they reappear, without reloading. On update, the previous difference sensor disappears for items without a price limit.

## 0.3.4

- Photo: pages without an image in their structured data (neither JSON-LD nor `og:image`) are now read through their main image element (`id="landingImage"`, first the large one, otherwise the normal one). Structured data still takes priority, and the request stays protected in the same way.

## 0.3.3

- New sensors on the item: **Highest price** (with time) and **Difference to price limit** (price minus limit; no value without a price limit). For existing items the highest price starts with the price of the first check after the update, an earlier history is not stored.
- New event `new_low` when the price falls below the previous lowest price (not on the first measurement). It fires in addition to `price_drop`. In notifications, "New lowest price" replaces the message "Price dropped" when both apply; with a price limit there is still no message for ordinary price drops.
- New image entity **Photo** with the picture of the product page (from the page's structured data). The image is loaded with the same protection checks as the page (public https targets only, every redirect checked individually, at most 3 MB, only JPEG, PNG, WebP, GIF and AVIF, no SVG) and is not fetched while the pause after a refusal is in effect.
- Diagnostics download on the device: state, settings and remaining pause time, without the address, product name and notification services.

## 0.3.2

- "Available" now shows "Yes" and "No" instead of "On" and "Off" (German "Ja" and "Nein"). The internal state stays `on` and `off`, so automations and history do not change.

## 0.3.1

- Bug fix: if a setting was changed on the device (for example the price limit), the timer for the next check restarted and the check was postponed. Now it is restarted only when the check interval really changes.

## 0.3.0

Caution, some entities change (see below).

- The percentage function is removed. There is only the price limit as a price in euros now. A stored percentage value is removed on start; if you had only set a percentage, you have no price limit afterwards.
- If a price limit is set, there are no more messages for ordinary price drops, only when the price limit is reached, plus "back in stock" and "sold out". If an item is available again and the price is already below the limit, only the message about the price limit is sent. The `dr37_lite_event` events remain unchanged; items without a price limit behave as before.
- Price limit and check interval are now number fields on the device ("Configuration" area), and the display in Home Assistant is a switch. Changes take effect immediately, without reloading and without an extra request. For the price limit, 0 means no limit.
- Removed are the sensors "Price limit", "Target price", "Price drop (percent)" and "Check interval" (replaced by the number fields, with new entity IDs `number.…`). The attribute `start_price` and the field `start_price` in the event are removed. The old entities are removed from the registry on start; automations that use them must be adjusted.
- Drop window: start and end are now times of day, plus an optional date. Without a date the window applies daily, with a date once; if the end is before the start, it runs past midnight. Existing windows are converted on start and stay one-time.
- Texts: "Also show in Home Assistant under Notifications", "Check during the window every (minutes)", note about the pause after a refusal removed.

## 0.2.5

- New sensors on the item: "Price limit" (effective value, calculated from target price and percentage of the start price, with attributes about its origin) and, under Diagnostics, "Target price" and "Price drop (percent)".

## 0.2.4

- New: drop window. For a drop you can enter a time window with start, end and a shorter check interval (1 to 60 minutes). The page is checked more often only there; a check runs right at the start and at the end.
- The smallest check interval is now 1 minute (before: 5), with a clear warning about the increased risk of being blocked. For short periods the drop window is the better choice.
- The pause after a refusal by a website also applies inside the window.
- Extended legal notice in the README.

## 0.2.3

- New: messages can additionally be shown under Notifications in the Home Assistant sidebar (checkbox "Show in Home Assistant" when adding an item and under Configure). They stay there until dismissed and contain a link to the item page.
- Test runs now use Python 3.14 with Home Assistant 2026.10.

## 0.2.2

- New sensor "Last check" (diagnostic): shows when the page was last fetched, even if the price has not changed.
- New action `dr37_lite.test_notification`: sends an example message through the chosen notification services.

## 0.2.1

- Tapping the phone notification opens the item page.

## 0.2.0

- Requests to the same website run one after another with a minimum gap; after a refusal the integration pauses for that website.
- Price limit also as a percentage below the start price.
- New action `dr37_lite.check_all`: check all items right away.

## 0.1.x

- Notification without your own automation, several services selectable.
- Message and waiting time when a request is refused (HTTP 429), log entry on refusal.
- Sensor "Check interval", warning on the interval field, devices and entities prefixed with "DR37-Lite".
- Security: TLS checks, dependencies with hashes, `pip-audit` in CI, Dependabot.

## 0.1.0

- First version: watch the price and availability of a product page in Home Assistant.
