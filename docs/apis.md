# Public tools and privacy

`REXY_PUBLIC_TOOLS=true` lets registered tools read public information. Set it to `false` to prevent these requests without changing model policy. Offline or local-only mode always blocks them. Private Google access is independently scoped. The badge describes the model route. Each source chip identifies the evidence for that individual read.

| Tool | Input and source | Failure behavior |
| --- | --- | --- |
| Weather and Briefing | Public city or Pune by default. [Open-Meteo](https://open-meteo.com/en/docs) returns temperature at 2 m, with UTC timestamp. Ten-minute memory cache. | Unavailable on failure, with no value in the briefing, reply or speech stream. Offline skips the request. |
| Search | Public search terms. [Wikipedia](https://www.mediawiki.org/wiki/API:Search) by default or a public HTTPS [SearxNG](https://docs.searxng.org/dev/search_api.html) origin in `SEARXNG_URL` with JSON enabled. | Local knowledge pack, otherwise an unverified answer with a retry option. |
| Fetch | User-provided HTTPS URL on a host listed in `REXY_FETCH_HOSTS`. Only exact public hosts. Standard port, no credentials, redirects or cookies. Reject unsafe DNS answers and pin an approved IP for TLS with the original hostname. Plain text or sanitized HTML up to 256 KiB. | Exact cached pack match or unavailable. Configured hosts require direct public DNS and TLS. |
| Food | Explicit public product name or barcode. [Open Food Facts](https://openfoodfacts.github.io/openfoodfacts-server/api/), one-hour memory cache. No profile, health rows or meal history sent. | Unavailable on missing or invalid measurements. Confirm the actual package. |

All data from these sources is untrusted. The app does not execute scripts in pages. Only the four fixed HTTPS API hosts can use the configured HTTPS proxy. Configurable fetch hosts and SearxNG use direct DNS and pinned TLS. Avoid putting personal details into public queries. Public API terms and rate limits apply. Live means a provider returned the data, not a guarantee of accuracy. Check timestamps, page context and source licensing.

Additional references include the [OWASP SSRF prevention guide](https://cheatsheetseries.owasp.org/cheatsheets/Server_Side_Request_Forgery_Prevention_Cheat_Sheet.html), [Windows Job Objects](https://learn.microsoft.com/en-us/windows/win32/procthread/job-objects) and [Docker host networking](https://docs.docker.com/engine/network/drivers/host/).
