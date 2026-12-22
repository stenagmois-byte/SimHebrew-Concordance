(() => {
  const modeButtons = [...document.querySelectorAll('[data-explorer-mode]')];
  const groupSearch = document.getElementById('explorer-group-search');
  const groupSearchWrap = document.getElementById('explorer-group-search-wrap');
  const groupSearchPrompt = document.getElementById('explorer-group-search-prompt');
  const loadStatus = document.getElementById('explorer-load-status');
  const badges = document.getElementById('explorer-badges');
  const detail = document.getElementById('explorer-detail');
  const selectedHeading = document.getElementById('explorer-selected-heading');
  const subdomainStep = document.getElementById('explorer-subdomain-step');
  const subdomainBadges = document.getElementById('explorer-subdomain-badges');
  const wordStep = document.getElementById('explorer-word-step');
  const wordSearch = document.getElementById('explorer-word-search');
  const wordStatus = document.getElementById('explorer-word-status');
  const overlapSummary = document.getElementById('explorer-lemma-overlap-summary');
  const overlapOnly = document.getElementById('explorer-overlap-only');
  const rootGroupsElement = document.getElementById('explorer-root-groups');
  const rootMore = document.getElementById('explorer-root-more');
  const bookFilter = document.getElementById('explorer-book-filter');
  const occurrencePanel = document.getElementById('explorer-occurrence-panel');
  const occurrenceHeading = document.getElementById('explorer-occurrence-heading');
  const resultStatus = document.getElementById('explorer-result-status');
  const results = document.getElementById('explorer-results');
  const loadMore = document.getElementById('explorer-load-more');
  const ROOT_PAGE_SIZE = 50;
  const OCCURRENCE_PAGE_SIZE = 40;

  const bookInfo = {
    '01': {name:'Genesis', short:'Gen', code:'GENESIS', volume:'Genesis'},
    '02': {name:'Exodus', short:'Ex', code:'EXODUS', volume:'Exodus'},
    '03': {name:'Leviticus', short:'Lev', code:'LEVITICUS', volume:'Leviticus'},
    '04': {name:'Numbers', short:'Num', code:'NUMBERS', volume:'Numbers'},
    '05': {name:'Deuteronomy', short:'Deu', code:'DEUTERONOMY', volume:'Deuteronomy'},
    '06': {name:'Joshua', short:'Jos', code:'JOSHUA', volume:'Joshua-Judges'},
    '07': {name:'Judges', short:'Jdg', code:'JUDGES', volume:'Joshua-Judges'},
    '08': {name:'1 Samuel', short:'1Sa', code:'1_SAMUEL', volume:'Samuel'},
    '09': {name:'2 Samuel', short:'2Sa', code:'2_SAMUEL', volume:'Samuel'},
    '10': {name:'1 Kings', short:'1Ki', code:'1_KINGS', volume:'Kings'},
    '11': {name:'2 Kings', short:'2Ki', code:'2_KINGS', volume:'Kings'},
    '12': {name:'Isaiah', short:'Isa', code:'ISAIAH', volume:'Isaiah'},
    '13': {name:'Jeremiah', short:'Jer', code:'JEREMIAH', volume:'Jeremiah'},
    '14': {name:'Ezekiel', short:'Eze', code:'EZEKIEL', volume:'Ezekiel'},
    '15': {name:'Hosea', short:'Hos', code:'HOSEA', volume:'The Twelve'},
    '16': {name:'Joel', short:'Joe', code:'JOEL', volume:'The Twelve'},
    '17': {name:'Amos', short:'Amo', code:'AMOS', volume:'The Twelve'},
    '18': {name:'Obadiah', short:'Oba', code:'OBADIAH', volume:'The Twelve'},
    '19': {name:'Jonah', short:'Jon', code:'JONAH', volume:'The Twelve'},
    '20': {name:'Micah', short:'Mic', code:'MICAH', volume:'The Twelve'},
    '21': {name:'Nahum', short:'Nah', code:'NAHUM', volume:'The Twelve'},
    '22': {name:'Habakkuk', short:'Hab', code:'HABAKKUK', volume:'The Twelve'},
    '23': {name:'Zephaniah', short:'Zep', code:'ZEPHANIAH', volume:'The Twelve'},
    '24': {name:'Haggai', short:'Hag', code:'HAGGAI', volume:'The Twelve'},
    '25': {name:'Zechariah', short:'Zec', code:'ZECHARIAH', volume:'The Twelve'},
    '26': {name:'Malachi', short:'Mal', code:'MALACHI', volume:'The Twelve'},
    '27': {name:'Psalms', short:'Psa', code:'PSALMS', volume:'The Psalms'},
    '28': {name:'Proverbs', short:'Pro', code:'PROVERBS', volume:'Proverbs'},
    '29': {name:'Job', short:'Job', code:'JOB', volume:'Job'},
    '30': {name:'Song of Songs', short:'Son', code:'SONG', volume:'The Five Scrolls'},
    '31': {name:'Ruth', short:'Rut', code:'RUTH', volume:'The Five Scrolls'},
    '32': {name:'Lamentations', short:'Lam', code:'LAMENTATIONS', volume:'The Five Scrolls'},
    '33': {name:'Qohelet', short:'Qoh', code:'QOHELET', volume:'The Five Scrolls'},
    '34': {name:'Esther', short:'Est', code:'ESTHER', volume:'The Five Scrolls'},
    '35': {name:'Daniel', short:'Dan', code:'DANIEL', volume:'Daniel-Ezra-Nehemiah'},
    '36': {name:'Ezra', short:'Ezr', code:'EZRA', volume:'Daniel-Ezra-Nehemiah'},
    '37': {name:'Nehemiah', short:'Neh', code:'NEHEMIAH', volume:'Daniel-Ezra-Nehemiah'},
    '38': {name:'1 Chronicles', short:'1Ch', code:'1_CHRONICLES', volume:'Chronicles'},
    '39': {name:'2 Chronicles', short:'2Ch', code:'2_CHRONICLES', volume:'Chronicles'}
  };

const lemmaToRoots = new Map();

  const fold = value => String(value ?? '').normalize('NFKC').toLocaleLowerCase().trim();
  const recordSearchCache = new WeakMap();
  const escapeHtml = value => String(value ?? '').replace(/[&<>"']/g, char => ({
    '&':'&amp;', '<':'&lt;', '>':'&gt;', '"':'&quot;', "'":'&#39;'
  }[char]));
  const hebrewCache = new Map();
  const entityDecoder = document.createElement('textarea');
  function decodeHtml(value) {
    const source = String(value ?? '');
    if (hebrewCache.has(source)) return hebrewCache.get(source);
    entityDecoder.innerHTML = source;
    const decoded = entityDecoder.value;
    hebrewCache.set(source, decoded);
    return decoded;
  }
// Maps folded English lemma -> Map(root -> { domains: Set, books: Set, count: number })
function isValidLemma(rawLemma) {
  const cleaned = (rawLemma || '').trim().toLowerCase();
  return Boolean(cleaned && cleaned !== '--' && cleaned !== 'is null' && cleaned !== 'null');
}


function buildLemmaRootMap(allRows) {
  lemmaToRoots.clear();
  for (const item of allRows) {
    const rawLemma = (item.l || '').trim();
    const root = (item.r || '').trim();
    if (!isValidLemma(rawLemma) || !root || root === '--') continue;

    const folded = fold(rawLemma);
    if (!lemmaToRoots.has(folded)) lemmaToRoots.set(folded, new Map());

    const rootMap = lemmaToRoots.get(folded);
    if (!rootMap.has(root)) {
      rootMap.set(root, { domains: new Set(), books: new Set(), isAramaic: false, count: 0 });
    }
    const meta = rootMap.get(root);
    if (item.d) meta.domains.add(item.d);
    if (item.a === 'A') meta.isAramaic = true;
    const book = String(item.k || '').split('_')[0];
    if (book) meta.books.add(bookInfo[book]?.name || book);
    meta.count += 1;
  }
}

  let mode = 'domain';
  let selectedKey = '';
  let selectedGroup = null;
  let activeScope = null;
  let activeGroupQuery = '';
  let baseWordGroups = new Map();
  let wordGroupsByRoot = [];
  let activeWords = new Map();
  let selectedWord = null;
  let visibleOccurrences = [];
  let rootLimit = ROOT_PAGE_SIZE;
  let occurrenceLimit = OCCURRENCE_PAGE_SIZE;
  let indexes = {domain:new Map(), book:new Map(), subdomain:new Map()};
  let interlinByKey = new Map();
  const interlinChapterCache = new Map();
  let translationByVerse = new Map();
  let translationPromise = null;

  function addToIndex(index, key, label, parent, item) {
    let group = index.get(key);
    if (!group) {
      group = {key, label, parent, rows:[]};
      index.set(key, group);
    }
    group.rows.push(item);
  }

  function buildIndexes(items) {
    indexes = {domain:new Map(), book:new Map(), subdomain:new Map()};
    buildLemmaRootMap(items);

    const rootSet = new Set(items.map(item => fold(item.r)).filter(r => r && r !== '--'));
    const crossRootLemmas = [...lemmaToRoots.values()].filter(roots => roots.size > 1);
    const rootsWithCrossLemmas = new Set(crossRootLemmas.flatMap(roots => [...roots]));

    for (const item of items) {
      const book = String(item.k || '').split('_')[0];
      const bookLabel = bookInfo[book]?.name || `Book ${book}`;
      const parent = item.p || '(Unassigned)';
      const subdomain = item.d || '(Unassigned)';
      addToIndex(indexes.domain, parent, parent, '', item);
      addToIndex(indexes.subdomain, `${parent}\u001f${subdomain}`, subdomain, parent, item);
      addToIndex(indexes.book, book, bookLabel, '', item);
    }

    overlapSummary.textContent = `${crossRootLemmas.length.toLocaleString()} English lemmas span multiple Hebrew roots, across ${rootsWithCrossLemmas.size.toLocaleString()} of ${rootSet.size.toLocaleString()} roots (${rootSet.size ? (100 * rootsWithCrossLemmas.size / rootSet.size).toFixed(1) : '0.0'}%).`;
  }

  function activeIndex() {
    return indexes[mode];
  }

  function setMode(nextMode) {
    mode = nextMode;
    groupSearchWrap.hidden = mode === 'domain';
    groupSearchPrompt.textContent = mode === 'book' ? 'Search books or words' : 'Search subdomains, books, or words';
    groupSearch.value = '';
    selectedKey = '';
    selectedGroup = null;
    activeScope = null;
    activeGroupQuery = '';
    baseWordGroups = new Map();
    detail.hidden = true;
    modeButtons.forEach(button => {
      const active = button.dataset.explorerMode === mode;
      button.classList.toggle('is-active', active);
      button.setAttribute('aria-pressed', active ? 'true' : 'false');
    });
    renderBadges();
  }

  function renderBadges() {
    const query = fold(groupSearch.value);
    const groups = [...activeIndex().values()]
      .filter(group => !query
        || fold(`${group.label} ${group.parent}`).includes(query)
        || group.rows.some(item => recordMatches(item, query)))
      .sort((a, b) => b.rows.length - a.rows.length || a.label.localeCompare(b.label));
    badges.innerHTML = groups.map(group => {
      const active = group.key === selectedKey;
      const label = mode === 'subdomain'
        ? `<span>${escapeHtml(group.label)} <small>· ${escapeHtml(group.parent)}</small></span>`
        : `<span>${escapeHtml(group.label)}</span>`;
      return `<button class="explorer-badge${active ? ' is-active' : ''}" type="button" data-group-key="${escapeHtml(group.key)}" aria-pressed="${active}">${label}<b>${group.rows.length.toLocaleString()}</b></button>`;
    }).join('');
    if (!groups.length) badges.innerHTML = '<p class="explorer-status">No matching groups.</p>';
  }

  function recordMatches(item, query) {
    // Callers pass an already-folded query; each row's searchable text is cached.
    const normalizedQuery = query;
    if (!normalizedQuery) return true;
    let searchable = recordSearchCache.get(item);
    if (searchable === undefined) {
      const bookId = String(item.k || '').split('_')[0];
      const book = bookInfo[bookId];
      searchable = fold([
        item.p, item.d, item.k, book?.name, book?.short, book?.code,
        item.h && decodeHtml(item.h), item.f, item.r, item.e, item.l
      ].filter(Boolean).join(' '));
      recordSearchCache.set(item, searchable);
    }
    return searchable.includes(normalizedQuery);
  }

  function exactBookMatch(query, rows) {
    if (!query) return '';
    const ids = [...new Set(rows.map(item => String(item.k || '').split('_')[0]))];
    const matches = ids.filter(id => {
      const book = bookInfo[id];
      return book && [book.name, book.short, book.code].some(value => fold(value) === query);
    });
    return matches.length === 1 ? matches[0] : '';
  }

  function renderSubdomains(parent) {
    const groups = [...indexes.subdomain.values()]
      .filter(group => group.parent === parent)
      .sort((a, b) => b.rows.length - a.rows.length || a.label.localeCompare(b.label));
    subdomainBadges.innerHTML = groups.map(group =>
      `<button class="explorer-badge" type="button" data-subdomain-key="${escapeHtml(group.key)}"><span>${escapeHtml(group.label)}</span><b>${group.rows.length.toLocaleString()}</b></button>`
    ).join('');
    if (!groups.length) subdomainBadges.innerHTML = '<p class="explorer-status">No subdomains in this domain.</p>';
  }

  function matrixHref(item) {
    const [book, chapter, verse] = String(item.k || '').split('_');
    const info = bookInfo[book];
    if (!info || !chapter || !verse) return '';
    const filename = `${info.code}_${chapter}_matrix.html`;
    const anchor = `${info.code}_${chapter}_${verse}`;
    const page = new URL(`musicscores/${encodeURIComponent(info.volume)}/${filename}`, window.location.href);
    page.hash = anchor;
    return page.href;
  }

  function verseKeyFromWordKey(key) {
    const parts = String(key || '').split('_');
    return parts.length >= 3 ? parts.slice(0, 3).join('_') : '';
  }

  function verseKeyFromTranslation(item) {
    const book = String(item.book_seq_no ?? '').padStart(2, '0');
    const chapter = String(item.chapter_cd ?? '').padStart(3, '0');
    const verse = String(item.verse_cd ?? '').padStart(3, '0');
    return book && chapter && verse ? `${book}_${chapter}_${verse}` : '';
  }

  function extractItems(data) {
    if (Array.isArray(data)) return data;
    if (Array.isArray(data?.items)) return data.items;
    if (Array.isArray(data?.results?.[0]?.items)) return data.results[0].items;
    return [];
  }

  function getChapterInterlin(book, chapter) {
    const cacheKey = `${book}_${chapter}`;
    if (interlinChapterCache.has(cacheKey)) return interlinChapterCache.get(cacheKey);
    const info = bookInfo[book];
    const request = (async () => {
      if (!info) return new Map();
      const path = `chapters/${info.code}/${info.code}_${chapter}.json`;
      const response = await fetch(new URL(path, window.location.href));
      if (!response.ok) throw new Error(`HTTP ${response.status} for ${path}`);
      const rows = extractItems(await response.json());
      return new Map(rows.filter(row => row.k).map(row => [row.k, row]));
    })().catch(() => new Map());
    interlinChapterCache.set(cacheKey, request);
    return request;
  }

  function loadTranslationIndex() {
    if (!translationPromise) {
      translationPromise = (async () => {
        const response = await fetch(new URL('translation.json', window.location.href));
        if (!response.ok) throw new Error(`HTTP ${response.status} for translation.json`);
        const data = await response.json();
        translationByVerse = new Map(
          extractItems(data)
            .map(item => [verseKeyFromTranslation(item), item.eng_text || ''])
            .filter(([key]) => key)
        );
      })().catch(() => {
        translationByVerse = new Map();
      });
    }
    return translationPromise;
  }

  async function loadOccurrenceSources(rows) {
    const chapters = new Map();
    for (const item of rows) {
      const [book, chapter] = String(item.k || '').split('_');
      if (book && chapter) chapters.set(`${book}_${chapter}`, [book, chapter]);
    }
    const chapterList = [...chapters.values()];
    for (let index = 0; index < chapterList.length; index += 6) {
      const batch = chapterList.slice(index, index + 6);
      const chapterMaps = await Promise.all(batch.map(([book, chapter]) => getChapterInterlin(book, chapter)));
      for (const chapterMap of chapterMaps) {
        for (const [key, row] of chapterMap) interlinByKey.set(key, row);
      }
    }
    await loadTranslationIndex();
  }

  function recordCard(item) {
    const [book, chapter, verse, word] = String(item.k || '').split('_');
    const info = bookInfo[book] || {name:`Book ${book}`, short:book};
    const reference = `${info.short} ${Number(chapter)}:${Number(verse)} · word ${Number(word)}`;
    const href = matrixHref(item);
    const hebrew = decodeHtml(item.h || '');
    const interlinItem = interlinByKey.get(item.k);
    const gloss = interlinItem?.e || item.e || '—';
    const fullVerse = translationByVerse.get(verseKeyFromWordKey(item.k));
    const link = href ? `<a href="${escapeHtml(href)}">${escapeHtml(reference)} ↗</a>` : escapeHtml(reference);
    return `<article class="word-card">
      <div class="word-card-top"><span>${link}</span></div>
      <div class="word-card-hebrew"><b lang="he" dir="rtl">${escapeHtml(hebrew)}</b><span class="word-card-gloss">${escapeHtml(gloss)}</span></div>
      ${fullVerse ? `<details><summary>Full verse translation</summary><p>${escapeHtml(decodeHtml(fullVerse))}</p></details>` : ''}
    </article>`;
  }

  function populateBookFilter(rows) {
    const bookIds = [...new Set(rows.map(item => String(item.k || '').split('_')[0]))]
      .sort((a, b) => Number(a) - Number(b));
    bookFilter.innerHTML = '<option value="all">All books</option>' + bookIds.map(id => {
      const name = bookInfo[id]?.name || `Book ${id}`;
      return `<option value="${escapeHtml(id)}">${escapeHtml(name)}</option>`;
    }).join('');
  }

function prepareWordGroups() {
    baseWordGroups = new Map();
    if (!activeScope) return;
    for (const item of activeScope.rows) {
      if (activeGroupQuery && !recordMatches(item, activeGroupQuery)) continue;
      const root = item.r || '(no root)';
      const form = item.f || '(no form)';
      const key = `${root}\u001f${form}`;
      let word = baseWordGroups.get(key);
      if (!word) {
        word = {
          key, root, form, rows: [], sharedLemmas: new Map(),
          lemmaCollisions: [], overlap: false, lemmaMatch: ''
        };
        baseWordGroups.set(key, word);
      }
      word.rows.push(item);
      const rawLemma = (item.l || '').trim();
      if (isValidLemma(rawLemma)) {
        const foldedLemma = fold(rawLemma);
        const rootMap = lemmaToRoots.get(foldedLemma);
        if (rootMap && rootMap.size > 1 && !word.sharedLemmas.has(foldedLemma)) {
          const roots = [...rootMap.entries()].map(([r, meta]) => ({
            root: r,
            url: rootConcordanceUrl(r),
            domains: [...meta.domains].join('/'),
            isAramaic: meta.isAramaic
          }));
          word.sharedLemmas.set(foldedLemma, { lemma: rawLemma, roots });
        }
      }
    }

    for (const word of baseWordGroups.values()) {
      word.overlap = word.sharedLemmas.size > 0;
      word.lemmaCollisions = [...word.sharedLemmas.values()];
      word.lemmaMatch = word.lemmaCollisions.map(col => col.lemma).join('; ');
    }
  }

  function buildWordGroups() {
    const selectedBook = bookFilter.value;
    const query = fold(wordSearch.value);
    const groups = new Map();
    for (const word of baseWordGroups.values()) {
      const rows = word.rows.filter(item =>
        (selectedBook === 'all' || String(item.k || '').split('_')[0] === selectedBook)
        && (!query || recordMatches(item, query))
      );
      if (!rows.length) continue;
      const hebrewCounts = new Map();
      for (const item of rows) {
        const hebrew = decodeHtml(item.h || '');
        if (hebrew) hebrewCounts.set(hebrew, (hebrewCounts.get(hebrew) || 0) + 1);
      }
      groups.set(word.key, {...word, rows, hebrewCounts});
    }

    activeWords = groups;
    const filtered = [...groups.values()].filter(word => !overlapOnly.checked || word.overlap);
    const byRoot = new Map();
    for (const word of filtered) {
      if (!byRoot.has(word.root)) byRoot.set(word.root, []);
      byRoot.get(word.root).push(word);
    }
    wordGroupsByRoot = [...byRoot.entries()].map(([root, words]) => ({
      root,
      words: words.sort((a, b) => b.rows.length - a.rows.length || a.form.localeCompare(b.form)),
      count: words.reduce((sum, word) => sum + word.rows.length, 0)
    })).sort((a, b) => b.count - a.count || a.root.localeCompare(b.root));
  }

  
  function representativeHebrew(word) {
    return [...word.hebrewCounts.entries()].sort((a, b) => b[1] - a[1])[0]?.[0] || '';
  }

  function renderWordGroups() {
    buildWordGroups();
    const totalForms = [...activeWords.values()].filter(word => !overlapOnly.checked || word.overlap).length;
    const visibleRoots = wordGroupsByRoot.slice(0, rootLimit);
    const scopeLabel = mode === 'subdomain'
      ? `${activeScope.parent} · ${activeScope.label}`
      : activeScope.label;
    wordStatus.textContent = `${totalForms.toLocaleString()} root-form badges across ${wordGroupsByRoot.length.toLocaleString()} roots in ${scopeLabel}. Select a Hebrew badge to see its occurrences.`;
    rootGroupsElement.innerHTML = visibleRoots.map(group => {
          const wordBadges = group.words.map(word => {
        const hebrew = representativeHebrew(word);
        const tooltip = `${word.form} · ${word.rows.length.toLocaleString()} occurrences · ${word.rows[0]?.l || 'no lemma'}`;
        const hasAramaic = word.rows.some(r => r.a === 'A');

        const collisionHtml = word.overlap && word.lemmaCollisions?.length
          ? `<span class="badge-overlap">${(word.lemmaCollisions || []).map(col => {
              const rootLinks = (col.roots || []).map(r => {
                const aramTag = r.isAramaic ? ' · Aram' : '';
                const link = r.url
                  ? `<a class="concordance-link" href="${escapeHtml(r.url)}" target="_blank" rel="noopener">${escapeHtml(r.root)}</a>`
                  : escapeHtml(r.root);
                return `${link} (${escapeHtml(r.domains)}${aramTag})`;
              }).join(' vs ');
              return `lemma: ${escapeHtml(col.lemma)}: ${rootLinks}`;
            }).join('; ')}</span>`
          : '';


        return `<div class="explorer-word-badge" role="button" tabindex="0" data-word-key="${escapeHtml(word.key)}" title="${escapeHtml(tooltip)}">
          <span class="badge-hebrew" lang="he" dir="rtl">${escapeHtml(hebrew || word.form)}</span>
          <span class="badge-form">${escapeHtml(word.form)}${hasAramaic ? ' <small class="aramaic-tag">[Aram]</small>' : ''}</span>
          ${collisionHtml}
          <span class="badge-count">${word.rows.length.toLocaleString()}</span>
        </div>`;
      }).join('');

      return `<section class="explorer-root-group">
        <h5 class="explorer-root-heading"><span>Root ${escapeHtml(group.root)}</span><small>${group.words.length.toLocaleString()} forms · ${group.count.toLocaleString()} records</small></h5>
        <div class="explorer-word-badges">${wordBadges}</div>
      </section>`;
    }).join('');
    if (!wordGroupsByRoot.length) rootGroupsElement.innerHTML = '<p class="explorer-status">No words match that search.</p>';
    rootMore.hidden = wordGroupsByRoot.length <= rootLimit;
    if (selectedWord) {
      const updated = activeWords.get(selectedWord.key);
      if (updated) selectWord(updated, false);
      else occurrencePanel.hidden = true;
    }
  }

  function selectWord(word, scroll = true) {
    selectedWord = word;
    occurrencePanel.hidden = false;
    const hebrew = representativeHebrew(word);
    occurrenceHeading.textContent = `${hebrew} · ${word.form} · root ${word.root}${word.overlap ? ' · English lemma overlap' : ''}`;
    occurrenceLimit = OCCURRENCE_PAGE_SIZE;
    renderOccurrences();
    if (scroll) occurrencePanel.scrollIntoView({block:'nearest', behavior:'smooth'});
    const selectedKey = word.key;
    resultStatus.textContent += ' Loading interlinear glosses and verse text…';
    loadOccurrenceSources(word.rows.slice(0, occurrenceLimit)).then(() => {
      if (selectedWord?.key === selectedKey) renderOccurrences();
    });
  }

  function renderOccurrences() {
    if (!selectedWord) return;
    visibleOccurrences = selectedWord.rows;
    resultStatus.textContent = `${visibleOccurrences.length.toLocaleString()} occurrences for this root-form pair; showing ${Math.min(occurrenceLimit, visibleOccurrences.length).toLocaleString()}.`;
    results.innerHTML = visibleOccurrences.slice(0, occurrenceLimit).map(recordCard).join('');
    loadMore.hidden = visibleOccurrences.length <= occurrenceLimit;
  }

  function openWordScope(group, query = '') {
    activeScope = group;
    activeGroupQuery = fold(query);
    subdomainStep.hidden = true;
    wordStep.hidden = false;
    occurrencePanel.hidden = true;
    selectedWord = null;
    const bookMatch = mode === 'subdomain' ? exactBookMatch(fold(query), group.rows) : '';
    wordSearch.value = '';
    rootLimit = ROOT_PAGE_SIZE;
    bookFilter.parentElement.hidden = mode === 'book';
    populateBookFilter(group.rows);
    if (bookMatch) bookFilter.value = bookMatch;
    prepareWordGroups();
    renderWordGroups();
  }

  function selectGroup(key) {
    selectedKey = key;
    selectedGroup = activeIndex().get(key) || null;
    if (!selectedGroup) return;
    detail.hidden = false;
    selectedHeading.textContent = mode === 'subdomain'
      ? `${selectedGroup.parent} · ${selectedGroup.label}`
      : selectedGroup.label;
    if (mode === 'domain') {
      wordStep.hidden = true;
      occurrencePanel.hidden = true;
      subdomainStep.hidden = false;
      renderSubdomains(selectedGroup.label);
    } else {
      openWordScope(selectedGroup, groupSearch.value);
    }
    renderBadges();
    detail.scrollIntoView({block:'nearest', behavior:'smooth'});
  }

  function selectSubdomain(key) {
    const group = indexes.subdomain.get(key);
    if (!group) return;
    selectedHeading.textContent = `${group.parent} · ${group.label}`;
    openWordScope(group, groupSearch.value);
    subdomainBadges.querySelectorAll('[data-subdomain-key]').forEach(button => {
      button.classList.toggle('is-active', button.dataset.subdomainKey === key);
    });
  }

  modeButtons.forEach(button => button.addEventListener('click', () => setMode(button.dataset.explorerMode)));
  groupSearch.addEventListener('input', () => {
    renderBadges();
    if (mode !== 'domain' && !detail.hidden && activeScope) {
      activeGroupQuery = fold(groupSearch.value);
      prepareWordGroups();
      renderWordGroups();
    }
  });
  wordSearch.addEventListener('input', () => {
    rootLimit = ROOT_PAGE_SIZE;
    renderWordGroups();
  });
  overlapOnly.addEventListener('change', () => {
    rootLimit = ROOT_PAGE_SIZE;
    renderWordGroups();
  });
  bookFilter.addEventListener('change', () => {
    rootLimit = ROOT_PAGE_SIZE;
    renderWordGroups();
  });
  rootMore.addEventListener('click', () => {
    rootLimit += ROOT_PAGE_SIZE;
    renderWordGroups();
  });
  loadMore.addEventListener('click', () => {
    const priorLimit = occurrenceLimit;
    occurrenceLimit += OCCURRENCE_PAGE_SIZE;
    const selectedKey = selectedWord?.key;
    const additionalRows = selectedWord?.rows.slice(priorLimit, occurrenceLimit) || [];
    loadOccurrenceSources(additionalRows).then(() => {
      if (selectedWord?.key === selectedKey) renderOccurrences();
    });
  });
  badges.addEventListener('click', event => {
    const button = event.target.closest('[data-group-key]');
    if (button) selectGroup(button.dataset.groupKey);
  });
  subdomainBadges.addEventListener('click', event => {
    const button = event.target.closest('[data-subdomain-key]');
    if (button) selectSubdomain(button.dataset.subdomainKey);
  });
  rootGroupsElement.addEventListener('click', event => {
    const button = event.target.closest('[data-word-key]');
    if (event.target.closest('a.concordance-link')) return;
    if (button) {
      const word = activeWords.get(button.dataset.wordKey);
      if (word) selectWord(word);
    }
  });

  rootGroupsElement.addEventListener('keydown', event => {
    if (event.target.closest('a.concordance-link')) return;
    if (event.key !== 'Enter' && event.key !== ' ') return;
    const button = event.target.closest('[data-word-key]');
    if (button) {
      event.preventDefault();
      const word = activeWords.get(button.dataset.wordKey);
      if (word) selectWord(word);
    }
  });


function rootConcordanceUrl(root) {
  if (!root || root === '--' || root.startsWith('(')) return '';
  // Replace Tet ('T') with 'f', lowercase for filename/anchor
  const normalized = root.replace(/T/g, 'f').toLowerCase();
  const prefix = normalized.slice(0, 2);
  return `${prefix}.html#${normalized}`;
}

  function initialBookId() {
    const requested = fold(new URLSearchParams(window.location.search).get('book')).replace(/[\s-]+/g, '_');
    if (!requested) return '';
    return Object.entries(bookInfo).find(([, info]) =>
      fold(info.code).replace(/[\s-]+/g, '_') === requested
      || fold(info.name).replace(/[\s-]+/g, '_') === requested
    )?.[0] || '';
  }

  async function loadData() {
    try {
      loadStatus.textContent = 'Loading the 305,000-word domain export…';
      const response = await fetch(new URL('domains.json', window.location.href));
      if (!response.ok) throw new Error(`HTTP ${response.status}`);
      let raw = (await response.text()).replace(/^\uFEFF/, '').trim();
      if (raw.startsWith('"items"')) raw = `{${raw}}`;
      const data = JSON.parse(raw);
      const items = Array.isArray(data) ? data : data.items;
      if (!Array.isArray(items)) throw new Error('The export has no items array.');
      buildIndexes(items);
      loadStatus.textContent = `${items.length.toLocaleString()} word records loaded. Select a badge to explore occurrences.`;
      const book = initialBookId();
      if (book) {
        setMode('book');
        selectGroup(book);
      } else {
        renderBadges();
      }
    } catch (error) {
      loadStatus.innerHTML = `<span class="explorer-error">Could not load domains.json (${escapeHtml(error.message)}). Open this page through the hosted site or a local web server so the browser can fetch the data file.</span>`;
    }
  }

  loadData();
})();
