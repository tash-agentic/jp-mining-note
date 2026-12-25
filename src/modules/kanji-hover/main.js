
/// {% set globals %}

// global cache for an entire card's kanji hover html
// maps key.word_reading -> serializable html string
var kanjiHoverCardCache = (typeof kanjiHoverCardCache !== "undefined" && kanjiHoverCardCache instanceof Map) ? kanjiHoverCardCache : new Map();

// maps kanji -> [array of used words, serializable html string]
var kanjiHoverCache = (typeof kanjiHoverCache !== "undefined" && kanjiHoverCache instanceof Map) ? kanjiHoverCache : new Map();


/// {% endset %}






/// {% set functions %}

// =============
//  Kanji Hover
// =============

const JPMNKanjiHover = (() => {

  const logger = new JPMNLogger("kanji-hover");
  const KANJI_CHAR_RE = /[\u4E00-\u9FAF]/;

  function jpmnShouldAutoFireKanjiHover() {
    if (typeof isMobile === "function" && isMobile()) {
      return true;
    }
    return (typeof window !== "undefined"
      && typeof window.matchMedia === "function"
      && window.matchMedia("(hover: none)").matches);
  }

  function extractClickedKanji(event, container) {
    if (event && typeof event.clientX === "number" && typeof event.clientY === "number") {
      let node = null;
      let offset = 0;
      if (typeof document.caretRangeFromPoint === "function") {
        const range = document.caretRangeFromPoint(event.clientX, event.clientY);
        if (range) {
          node = range.startContainer;
          offset = range.startOffset;
        }
      } else if (typeof document.caretPositionFromPoint === "function") {
        const pos = document.caretPositionFromPoint(event.clientX, event.clientY);
        if (pos) {
          node = pos.offsetNode;
          offset = pos.offset;
        }
      }
      if (node && node.nodeType === 3 && typeof node.data === "string") {
        const at = node.data[offset];
        if (at && KANJI_CHAR_RE.test(at)) {
          return at;
        }
        const before = offset > 0 ? node.data[offset - 1] : "";
        if (before && KANJI_CHAR_RE.test(before)) {
          return before;
        }
      }
    }

    const rawTarget = event ? event.target : null;
    if (rawTarget) {
      if (rawTarget.nodeType === 3 && typeof rawTarget.data === "string") {
        const m = rawTarget.data.match(KANJI_CHAR_RE);
        if (m) {
          return m[0];
        }
      } else {
        const text = rawTarget.textContent || rawTarget.innerText || "";
        const m = text.match(KANJI_CHAR_RE);
        if (m) {
          return m[0];
        }
        if (typeof rawTarget.closest === "function") {
          const ruby = rawTarget.closest("ruby");
          if (ruby) {
            const rubyMatch = (ruby.textContent || "").match(KANJI_CHAR_RE);
            if (rubyMatch) {
              return rubyMatch[0];
            }
          }
        }
      }
    }

    const fallbackText = container ? (container.textContent || container.innerText || container.innerHTML || "") : "";
    const fallbackMatch = fallbackText.match(KANJI_CHAR_RE);
    return fallbackMatch ? fallbackMatch[0] : null;
  }

  // element outside async function to prevent double-adding due to anki funkyness
  let wordReading = document.getElementById("dh_reading");
  let kanjiHoverEnabled = false;

  // realistically, key should be good enough since we assume that key has no duplicates
  // however, just in case, wordreading is added
  // note that even if the key is a duplicate, if the wordreading is literally the same,
  // then it should get the exact same result regardless, so this key is still valid
  const keyHTML = document.getElementById("hidden_key").innerHTML;
  const wordReadingHTML = document.getElementById("hidden_word_reading").innerHTML;
  const cacheKey = `${keyHTML}.${wordReadingHTML}`

  class JPMNKanjiHover {
    constructor() {
      const displayPitchAccent = {{ utils.opt("modules", "kanji-hover", "display-pitch-accent") }}
      const displayPitchAccentHover = {{ utils.opt("modules", "kanji-hover", "display-pitch-accent-hover-only") }}
      this.tooltipBuilder = new JPMNTooltipBuilder(displayPitchAccent, displayPitchAccentHover);
      this.ankiConnectHelper = new JPMNAnkiConnectActions();
      this.runPromise = null;
      this.hasRendered = false;
      this.pendingTapSeq = 0;
    }


    getWordReadings(nonNewCardInfo, newCardInfo) {
      let wordsArr = []

      for (const card of nonNewCardInfo) {
        wordsArr.push(card["fields"]["WordReading"]["value"])
      }
      for (const card of newCardInfo) {
        wordsArr.push(card["fields"]["WordReading"]["value"])
      }

      return wordsArr;
    }

    addBrowseOnClick() {
      if ({{ utils.opt("modules", "kanji-hover", "click-word-to-browse") }}) {
        this.tooltipBuilder.addBrowseOnClick(`.dh-left__reading .hover-tooltip__word-div`);
      }
    }


    buildString(character, nonNewCardInfo, newCardInfo) {

      /*
       * <span class="hover-wrapper">
       *   <span class="hover-text"> (kanji) </span>
       *   <span class="hover-tooltip-wrapper">
       *     <span class="hover-tooltip"> ... </span>
       *   </span>
       * </span>
       *
       */

      // wrapper element that isn't used, to get the inner html

      const kanjiHoverWrapper = document.createElement('span');
      kanjiHoverWrapper.classList.add("hover-wrapper");

      const kanjiSpan = document.createElement('span');
      kanjiSpan.classList.add("hover-text");
      kanjiSpan.textContent = character;

      const tooltipWrapperSpan = document.createElement('span');
      tooltipWrapperSpan.classList.add("hover-tooltip-wrapper");

      const tooltipSpan = document.createElement('span');
      tooltipSpan.classList.add("hover-tooltip");
      tooltipSpan.classList.add("hover-tooltip--kanji-hover");

      let count = 0;


      for (const card of nonNewCardInfo) {
        const cardDiv = this.tooltipBuilder.buildCardDiv(card, character);
        if (count >= 1) {
          cardDiv.classList.add("hover-tooltip--not-first");
        }
        count++;

        tooltipSpan.appendChild(cardDiv);
      }

      for (const card of newCardInfo) {
        const cardDiv = this.tooltipBuilder.buildCardDiv(card, character, /*isNew=*/true);
        if (count >= 1) {
          cardDiv.classList.add("hover-tooltip--not-first");
        }
        count++;

        tooltipSpan.appendChild(cardDiv);
      }


      // 0 length checks
      if (nonNewCardInfo.length + newCardInfo.length == 0) {
        tooltipSpan.textContent = "Kanji not found.";
      }

      tooltipWrapperSpan.appendChild(tooltipSpan)
      kanjiHoverWrapper.appendChild(kanjiSpan);
      kanjiHoverWrapper.appendChild(tooltipWrapperSpan);

      return kanjiHoverWrapper.outerHTML;
    }


    // multi query result, in the format of
    // [kanji 1 (non-new), kanji 1 (new), kanji 2 (non-new), kanji 2 (new), etc.]
    async cardQueries(kanjiArr) {
      if (!kanjiArr || kanjiArr.length === 0) {
        return [];
      }

      const cardTypeName = '{{ NOTE_FILES("templates", note.card_type, "name").item() }}';
      const keyEsc = this.ankiConnectHelper.escapeStr(keyHTML);
      const wordReadingEsc = this.ankiConnectHelper.escapeStr(wordReadingHTML);
      const queries = [];

      for (const character of kanjiArr) {
        let baseQuery = `(-"Key:${keyEsc}" Word:*${character}* "card:${cardTypeName}" -"WordReading:${wordReadingEsc}") `;

        logger.debug(`query: ${baseQuery}`, 1);

        const nonNewQuery = baseQuery + {{ utils.opt("modules", "kanji-hover", "non-new-query") }};
        const newQuery = baseQuery + {{ utils.opt("modules", "kanji-hover", "new-query") }};
        logger.debug(`nonNewQuery: ${nonNewQuery}`, 1);
        logger.debug(`newquery: ${newQuery}`, 1);

        queries.push(nonNewQuery);
        queries.push(newQuery);
      }

      return await this.ankiConnectHelper.queryMany(queries);
    }



    async getCardsInfo(queryResults) {
      if (!queryResults || queryResults.length === 0) {
        return [];
      }

      logger.assert(queryResults.length % 2 == 0, "query results not even");

      const maxNonNewOldest = {{ utils.opt("modules", "kanji-hover", "max-non-new-oldest") }};
      const maxNonNewLatest = {{ utils.opt("modules", "kanji-hover", "max-non-new-latest") }};
      const maxNewLatest = {{ utils.opt("modules", "kanji-hover", "max-new-latest") }};

      const idLists = [];
      for (let i = 0; i < queryResults.length / 2; i++) {
        // ids are equivalent to creation dates, so sorting ids is equivalent to
        // sorting to card creation date (copy first so cached arrays stay unmutated)
        const nonNewCardIds = Array.from(queryResults[i * 2] || []).sort((a, b) => a - b);
        const newCardIds = Array.from(queryResults[i * 2 + 1] || []).sort((a, b) => a - b);

        const [nonNewResultIds, newResultIds] = this.ankiConnectHelper.filterCards(
          nonNewCardIds, newCardIds,
          maxNonNewOldest, maxNonNewLatest, maxNewLatest
        );

        idLists.push(nonNewResultIds);
        idLists.push(newResultIds);
      }

      return await this.ankiConnectHelper.cardsInfoMany(idLists);
    }

    ensureRun() {
      if (this.runPromise === null) {
        this.runPromise = this.run().catch((err) => {
          if (jpmnIsAbortError(err)) {
            return;
          }
          this.runPromise = null;
          throw err;
        });
      }
      return this.runPromise;
    }

    async run() {
      {% if "time-performance" in modules.keys() %}
      let tpID = "async kanji-hover";
      TIME_PERFORMANCE.start(tpID);
      {% endif %}

      try {
        if (this.ankiConnectHelper.isStale()) {
          return;
        }

        const readingHTML = wordReading.innerHTML;

        // uses cache if it already exists
        let kanjiSet = new Set(); // set of kanjis that requires api calls
        // regex shamelessly stolen from cade's kanji hover:
        // https://github.com/cademcniven/Kanji-Hover/blob/main/_kanjiHover.js
        const regex = /([\u4E00-\u9FAF])(?![^<]*>|[^<>]*<\/g)/g;
        const matches = readingHTML.matchAll(regex);
        for (const match of matches) {
          kanjiSet.add(match[0]);
        }

        let kanjiDict = {};
        let wordReadings = {}; // used only for the cache

        // attempts to fill out the kanji dict with cached entries
        for (let kanji of [...kanjiSet]) {
          // also checks that the current word is not used
          if (kanjiHoverCache.has(kanji)) {
            const cached = jpmnCacheGet(kanjiHoverCache, kanji);
            if (!cached[0].includes(wordReadingHTML)) {
              logger.debug(`Using cached kanji ${kanji}`);
              kanjiDict[kanji] = cached[1];
              kanjiSet.delete(kanji);
            }
          }
        }

        // only calls the api on the needed kanjis
        const kanjiArr = [...kanjiSet];
        if (kanjiArr.length > 0) {
          const queryResults = await this.cardQueries(kanjiArr);
          if (this.ankiConnectHelper.isStale()) {
            return;
          }
          const cardsInfo = await this.getCardsInfo(queryResults);
          if (this.ankiConnectHelper.isStale()) {
            return;
          }

          logger.debug(`New kanjis: [${kanjiArr.join(", ")}]`);

          for (const [i, character] of kanjiArr.entries()) {
            const nonNewCardInfo = cardsInfo[i * 2] || [];
            const newCardInfo = cardsInfo[i * 2 + 1] || [];

            kanjiDict[character] = this.buildString(character, nonNewCardInfo, newCardInfo);
            wordReadings[character] = this.getWordReadings(nonNewCardInfo, newCardInfo);
          }
        }

        const kanjiKeys = Object.keys(kanjiDict);
        if (kanjiKeys.length > 0) { // an empty kanjiDict seems to replace every empty space
          const re = new RegExp("(" + kanjiKeys.join("|") + ")(?![^<]*>|[^<>]*<\\/g)", "g");
          const resultHTML = readingHTML.replace(re, function (matched) {
            return `<span data-kanji-hover="${matched}">${kanjiDict[matched]}</span>`;
          });
          if (resultHTML !== readingHTML) {
            wordReading.innerHTML = resultHTML;
          }
        }

        this.hasRendered = true;

        // caches serializable HTML strings (never DOM subtrees)
        jpmnCacheSet(kanjiHoverCardCache, cacheKey, wordReading.innerHTML, JPMN_KANJI_HOVER_CARD_CACHE_MAX);

        for (const character of kanjiArr) {
          jpmnCacheSet(kanjiHoverCache, character, [wordReadings[character], kanjiDict[character]], JPMN_KANJI_HOVER_CACHE_MAX);
        }

        this.addBrowseOnClick();
      } finally {
        {% if "time-performance" in modules.keys() %}
        TIME_PERFORMANCE.stop(tpID, true);
        TIME_PERFORMANCE.reset(tpID);
        {% endif %}
      }
    }

    runMode() {
      const mode = {{ utils.opt("modules", "kanji-hover", "mode") }};
      // Only touch/mobile auto-fires; narrow desktop windows (<=850px with a mouse)
      // keep mode 1 hover deferral and forward first click under .tap-tooltips.
      if (mode === 0 || jpmnShouldAutoFireKanjiHover()) {
        this.ensureRun();
      } else { // === 1
        wordReading.onmouseover = (() => {
          // replaces the function with null to avoid calling repeatedly
          wordReading.onmouseover = null;
          this.ensureRun();
        });

        const tapActive = document.documentElement.classList.contains("tap-tooltips")
          || (typeof jpmnUseTapTooltips === "function" && jpmnUseTapTooltips());
        if (tapActive) {
          let pendingOutsideCancel = false;
          const cancelOnOutsideClick = (event) => {
            if (this.ankiConnectHelper.isStale() || this.hasRendered) {
              return;
            }
            const rawTarget = event ? event.target : null;
            const insideReading = rawTarget && (
              rawTarget === wordReading
              || (typeof wordReading.contains === "function" && wordReading.contains(rawTarget))
            );
            if (!insideReading) {
              this.pendingTapSeq++;
            }
          };

          wordReading.addEventListener("click", (event) => {
            if (this.hasRendered || this.ankiConnectHelper.isStale()) {
              return;
            }
            const clickedKanji = extractClickedKanji(event, wordReading);
            wordReading.onmouseover = null;
            const clickSeq = ++this.pendingTapSeq;
            if (!pendingOutsideCancel) {
              pendingOutsideCancel = true;
              document.addEventListener("click", cancelOnOutsideClick);
            }
            this.ensureRun().then(() => {
              if (this.ankiConnectHelper.isStale() || !this.hasRendered || clickSeq !== this.pendingTapSeq || !clickedKanji) {
                return;
              }
              const opener = wordReading.querySelector(`[data-kanji-hover="${clickedKanji}"] .hover-text`)
                || wordReading.querySelector(".hover-text");
              if (!opener) {
                return;
              }
              document.querySelectorAll(".hover-text--frozen").forEach((el) => {
                if (el !== opener) {
                  el.classList.remove("hover-text--frozen");
                  if (el.nextElementSibling) {
                    el.nextElementSibling.style.transform = "";
                  }
                }
              });
              opener.classList.add("hover-text--frozen");
              if (typeof jpmnPlaceTapTooltip === "function") {
                jpmnPlaceTapTooltip(opener);
              }
            }).catch(() => {});
          });
        }
      }
    }


    runAfterDelay() {

      if (kanjiHoverEnabled) {
        logger.debug("Kanji hover is already enabled");
        return;
      }
      kanjiHoverEnabled = true;

      if (kanjiHoverCardCache.has(cacheKey)) {
        logger.debug("Card was cached");
        wordReading.innerHTML = jpmnCacheGet(kanjiHoverCardCache, cacheKey);
        this.hasRendered = true;
        this.addBrowseOnClick();
        return;
      }

      let delay = {{ utils.opt("modules", "kanji-hover", "load-delay") }};
      if (delay === 0) {
        this.runMode();
      } else {
        jpmnSetCardTimeout(() => {
          this.runMode();
        }, delay, this.ankiConnectHelper.cardEpoch);
      }

    }

  }

  return JPMNKanjiHover;

})();

/// {% endset %}






/// {% set run %}

// Desktop runs immediately. A phone runs after AnkiConnect answers,
// so Kioku can use the same lookups and AnkiDroid stays quiet.
if ({{ utils.opt("modules", "kanji-hover", "enabled") }}) {
  const epoch = jpmnCardEpoch;
  jpmnAnkiConnectReady({{ utils.opt("enable-ankiconnect-features") }}).then((ok) => {
    if (!ok || epoch !== jpmnCardEpoch) {
      return;
    }
    jpmnInstallTapTooltips();
    const kanjiHover = new JPMNKanjiHover();
    kanjiHover.runAfterDelay();
  });
}

/// {% endset %}
