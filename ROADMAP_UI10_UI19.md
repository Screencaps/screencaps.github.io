# SCREENCAPS — этап 2

UI10: новогодняя главная (в разработке). Далее UI11 карточки; UI12 сезоны и серии; UI13 похожие; UI14 обновления; UI15 коллекции; UI16 фильтры; UI17 библиотека; UI18 поделиться; UI19 контроль качества.

UI10: зимняя палитра на обычных страницах, новогодний блок главной. Без тяжёлых изображений, анимации или новых скриптов. «Голодные игры» и «Новогодняя» остаются отдельными коллекциями с собственным оформлением. Существующий каталог остаётся на главной, быстрый переход #search. UI09 переносится выше без изменения HTML рейтинга и алгоритма. До 8 новых произведений и до 8 обновлённых серий из подтверждённых дат без повторных URL. При пустых данных полка скрыта. Существующая лента, статистика, фильтры, старые URL, избранное и история сохранены. Изображения ленивые. Сборка не меняет исходные данные.

Каждое улучшение: отдельная ветка, тесты, проверка UI08/UI09, разрешение на merge, проверка действующего сайта. Базу, привязки и V7.4 не менять. PUBLISH не запускать. Токен только в существующем секрете.

Поправка UI10: нейтральная графитовая основа вместо зелёной, праздничные детали только в витрине. Восстановлен генератор christmas-data.json. Подтверждённые записи листа «Коллекции» зафиксированы снимком на 13.12.2026 (241 ID, без описаний и источников); при дальнейших изменениях листа требуется обновить снимок. Дополнительно — фильмы/мультфильмы и спецвыпуски по явным праздничным названиям. Не добавлять отклонённые или непроверенные серии; проверять родительский ID и существование целевого файла. База не изменяется.


UI10 cinematic winter: snowy navy palette, existing chosen banner in the Christmas collection (assets/sc-christmas-banner.webp, 1600×800 WebP), without old illustrated tree, unobtrusive optional snow, responsive full image and accessible heading. Upload the asset to the review branch to trigger checks; do not merge without verified results. The artwork contains recognizable fictional characters/likenesses: third-party rights are not verified; no claim of clearance. Collection data unchanged.


UI11 review: canonical work pages only. Responsive poster/metadata overview, readable title, compact filter chips, description section, styled existing VK links and action row. Every original card is recoverable byte-for-byte; no changes to episodes, seasons, collection content, redirects, snapshot, IDs, or source sheets. Review before merging.


UI12 review: seasonal progress derived from the existing displayed episode statuses (merged ranges counted as logical episodes, bonuses included as in the original total). Native collapsible seasons, local jump links, clearer statuses, responsive episode grid and episode navigation. Special releases remain separate; no source changes. Exact restoration, unchanged redirects and unrelated files, all UI08–UI11 regressions and browser tests required before merge.


UI13 review: up to six same-category related works using normalized genres/directors, country, year proximity and a small bonus for available frames. At least one shared genre or director required. No duplicate identities or self-links, no new metadata requests; use existing poster sources, lazy loading, hide empty shelves. Canonical work pages only, previous HTML exactly recoverable. Full UI08–UI12 regression, scope and browser checks before merge.


UI14 review: remove duplicate legacy recent list from home after UI10; preserve both showcase shelves and fast catalog. Updates page groups existing dated episode records by exact parent ID and season; each original dated entry and target remains accessible, including merged aliases and gaps. Existing category/type filters count original entries, 40 groups per page with JS, full static history without JS. Posters reuse existing sources. Only index.html, updates.html and new scoped assets change in generated output. Full UI08–UI13 regression and live validation required.


UI15 review: generated collection directory from collections-registry.json. Reuse existing local winter and Panem banner assets. Christmas counter = distinct published collection records in christmas-data.json; Panem = distinct linked film cards / displayed franchise slots (not a claim of available frames). Preserve individual collection pages/data, original directory links, header/footer, canonical and sitemap. To add a future collection, first create its page, local cover and generated data source through the existing site build (register its URL in sitemap/navigation as appropriate), then append one registry record with unique slug, title, kind, description, href, cover, theme (winter/panem/neutral), and counter {type: json_records or linked_cards, source: filename}. json_records requires an array of unique existing catalog hrefs; linked_cards requires article.collection-card slots and a.collection-link film targets. No sheet edits or external metadata calls. Full UI08–UI14 regression and live validation required.


UI16 review: home-only adaptive disclosure panel, native checkbox genre choices (retain the original AND/intersection semantics and native select state), availability filter based on the same local materials predicate as UI13, removable active filters, existing reset and alphabet, navigation state extended with availability and disclosure state. Existing snapshot schema/assets and legacy URLs preserved, no extra network requests; ready-ID set computed at build time. Full UI08–UI15 regression and live validation required.


UI17 review: private (noindex, no sitemap) /library.html, shared existing sc_favorites_v1 and sc_history_v1 keys and separate sc_library_v2 watch/group storage; old pages and links unchanged. Local browser only, no registration or network transfer. JSON v2 export/import with 2 MB limit, validation, confirmation and merge by canonical IDs and collection name; preserve unavailable IDs, reject invalid input before writes and attempt rollback if storage fails. New watch/group actions on work and episode details. Full UI08–UI16 regression and live validation required.


UI18 review: shared menu on canonical works, episodes, collections, updates and home; no private library URLs; clean HTTPS links, explicit external-service actions, native share when available, clipboard/manual fallback, local QR Model 2 (reference-tested). Preserve existing title/description and real poster URLs, use branded fallback and local 1200×630 themed JPEG collection previews. Preserve body bytes, redirects and data. Full UI08–UI17 regression and live validation required.


UI19 review: audit generated HTML and references, accessibility, privacy, canonical and sitemap, all UI08–UI18 browser regressions, local performance budgets, and report artifacts. Fix legacy share links and placement, add keyboard skip navigation. Static audit runs before every Pages deployment; critical failures stop upload. See QUALITY_UI19.md. No source-sheet mutations or PUBLISH. Final closure requires successful review and public-site verification.
