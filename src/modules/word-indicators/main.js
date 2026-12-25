/// {% set globals %}

var similarWordsCardCache = (typeof similarWordsCardCache !== "undefined" && similarWordsCardCache instanceof Map) ? similarWordsCardCache : new Map();

/// {% endset %}

/// {% set functions %}

/// {# {% include "jp-mining-note/partials/info_circle_svg.html" %} #}

const JPMNSameReadingIndicator = (() => {

  let enabled = false;

  const logger = new JPMNLogger("word-indicators");
  const key = document.getElementById("hidden_key").innerHTML;

  const indicatorNewClass = "dh-left__similar-words-indicator--new";
  const mainWordClass = "dh-left__similar-words-indicators-main-word";
  const addPaddingClass = "dh-left--with-similar-word-indicators";

  const queryWordDiv = `.dh-left__similar-words-indicators .hover-tooltip__word-div`;

  const cardTypeName = 'Mining Card';
  const noteName = '{{ NOTE_FILES("model-name").item() }}';
  const wordHTML = document.getElementById("hidden_word").innerHTML;
  const wrhHTML = document.getElementById("hidden_word_reading_hiragana").innerHTML;

  const dhLeftEle = document.getElementById("dh_left");

  const localPositionsEle = document.getElementById("hidden_pa_positions");
  const localAjtEle = document.getElementById("hidden_ajt_word_pitch");
  const localOverrideEle = document.getElementById("hidden_pa_override");
  const localOverrideTextEle = document.getElementById("hidden_pa_override_text");
  const localReadingEle = document.getElementById("hidden_word_reading");

  const indicatorSame   = document.getElementById("same_word_indicator");
  const indicatorSameTT = document.getElementById("same_word_indicator_tooltip");

  const indicatorKanji   = document.getElementById("same_kanji_indicator");
  const indicatorKanjiTT = document.getElementById("same_kanji_indicator_tooltip");

  const indicatorReading   = document.getElementById("same_reading_indicator");
  const indicatorReadingTT = document.getElementById("same_reading_indicator_tooltip");


  const baseQuery = `"card:${cardTypeName}" "note:${noteName}" -WordReadingHiragana:`;
  const nonNewQueryPartial = {{ utils.opt("modules", "word-indicators", "non-new-query") }};
  const newQueryPartial = {{ utils.opt("modules", "word-indicators", "new-query") }};

  class IndicatorInfo {
    constructor(baseIndicatorQuery, indicatorDiv, indicatorTooltipDiv, label) {
      this.newQuery = `(${baseQuery} ${baseIndicatorQuery}) (${newQueryPartial})`;
      this.nonNewQuery = `(${baseQuery} ${baseIndicatorQuery}) (${nonNewQueryPartial})`;
      this.indicatorDiv = indicatorDiv;
      this.indicatorTooltipDiv = indicatorTooltipDiv;
      this.label = label;
    }
  }

  class IndicatorCache {
    constructor() {
      this.word = ""
      this.kanji = ""
      this.reading = ""
    }
  }

  class JPMNSameReadingIndicator {
    constructor() {
      const displayPitchAccent = {{ utils.opt("modules", "word-indicators", "display-pitch-accent") }}
      const displayPitchAccentHover = {{ utils.opt("modules", "word-indicators", "display-pitch-accent-hover-only") }}
      this.ankiConnectHelper = new JPMNAnkiConnectActions();
      this.tooltipBuilder = new JPMNTooltipBuilder(displayPitchAccent, displayPitchAccentHover);

      const wordText = this.ankiConnectHelper.escapeStr(wordHTML);
      const wrhText = this.ankiConnectHelper.escapeStr(wrhHTML);

      const baseWordQuery =     `"Word:${wordText}" "WordReadingHiragana:${wrhText}"`;
      const baseKanjiQuery =    `"Word:${wordText}" -"WordReadingHiragana:${wrhText}"`;
      const baseReadingQuery = `-"Word:${wordText}"  "WordReadingHiragana:${wrhText}"`;

      const wordIndicatorInfo = new IndicatorInfo(
        baseWordQuery,
        indicatorSame,
        indicatorSameTT,
        "word",
      )

      const kanjiIndicatorInfo = new IndicatorInfo(
        baseKanjiQuery,
        indicatorKanji,
        indicatorKanjiTT,
        "kanji",
      )

      const readingIndicatorInfo = new IndicatorInfo(
        baseReadingQuery,
        indicatorReading,
        indicatorReadingTT,
        "reading",
      )

      this.indicatorsArray = [wordIndicatorInfo, kanjiIndicatorInfo, readingIndicatorInfo];

    }

    buildString(nonNewCardInfo, newCardInfo) {

      let tooltipSpan = document.createElement('span');

      const currentCardDiv = document.createElement('div');

      const currentWordDiv = this.tooltipBuilder.buildWordDiv(
        localReadingEle.innerHTML,
        localPositionsEle,
        localAjtEle,
        localOverrideEle,
        localOverrideTextEle,
        null
      );
      currentCardDiv.appendChild(currentWordDiv);
      currentCardDiv.classList.add(mainWordClass);
      tooltipSpan.appendChild(currentCardDiv);

      for (const card of nonNewCardInfo) {
        const cardDiv = this.tooltipBuilder.buildCardDiv(card, null);
        cardDiv.classList.add("hover-tooltip--not-first");

        tooltipSpan.appendChild(cardDiv);
      }

      for (const card of newCardInfo) {
        const cardDiv = this.tooltipBuilder.buildCardDiv(card, null, true);
        cardDiv.classList.add("hover-tooltip--not-first");

        tooltipSpan.appendChild(cardDiv);
      }

      return tooltipSpan.innerHTML;

    }

    addBrowseOnClick() {
      if ({{ utils.opt("modules", "word-indicators", "click-word-to-browse") }}) {
        this.tooltipBuilder.addBrowseOnClick(queryWordDiv);
      }
    }

    renderIndicator(indicatorStr, indicatorInfo, isNew) {
      indicatorInfo.indicatorTooltipDiv.innerHTML = indicatorStr;
      if (isNew) {
        indicatorInfo.indicatorDiv.classList.add(indicatorNewClass);
      }
      indicatorInfo.indicatorDiv.style.display = "inline-block"; // doesn't matter because position is absolute

      dhLeftEle.classList.toggle("dh-left--with-similar-word-indicators", true);
    }

    runAfterDelay(delay) {
      if (enabled) {
        logger.debug("Already enabled");
        return;
      }
      enabled = true;

      if (similarWordsCardCache.has(key)) {
        logger.debug("Card was cached");
        const indicatorCache = jpmnCacheGet(similarWordsCardCache, key);
        const toRender = [];

        for (let i = 0; i < this.indicatorsArray.length; i++) {
          const indicatorInfo = this.indicatorsArray[i];
          const indicatorStr = indicatorCache[indicatorInfo.label];
          if (indicatorStr && indicatorStr.length !== 0) {
            toRender.push([indicatorStr, indicatorInfo]);
          }
        }

        if (toRender.length > 0) {
          this.ankiConnectHelper.cardIsNew().then((isNew) => {
            if (this.ankiConnectHelper.isStale()) {
              return;
            }
            for (const [indicatorStr, indicatorInfo] of toRender) {
              this.renderIndicator(indicatorStr, indicatorInfo, isNew);
            }
            this.addBrowseOnClick();
          }).catch((err) => {
            if (jpmnIsAbortError(err)) {
              return;
            }
            throw err;
          });
        }
      } else if (delay === 0) {
        this.run();
      } else {
        jpmnSetCardTimeout(() => {
          this.run();
        }, delay, this.ankiConnectHelper.cardEpoch);
      }
    }

    async run() {
      {% if "time-performance" in modules.keys() %}
      let tpID = "async word-indicators";
      TIME_PERFORMANCE.start(tpID);
      {% endif %}

      try {
        if (this.ankiConnectHelper.isStale()) {
          return;
        }

        const keySentQuery = this.ankiConnectHelper.getKeySentQuery();
        const queries = [];
        for (const indicatorInfo of this.indicatorsArray) {
          queries.push(`-(${keySentQuery}) ${indicatorInfo.nonNewQuery}`);
          queries.push(`-(${keySentQuery}) ${indicatorInfo.newQuery}`);
        }

        const queryResults = await this.ankiConnectHelper.queryMany(queries);
        if (this.ankiConnectHelper.isStale()) {
          return;
        }

        const maxNonNewOldest = {{ utils.opt("modules", "word-indicators", "max-non-new-oldest") }};
        const maxNonNewLatest = {{ utils.opt("modules", "word-indicators", "max-non-new-latest") }};
        const maxNewLatest = {{ utils.opt("modules", "word-indicators", "max-new-latest") }};

        const idListsToFetch = [];
        const hasMatches = [];
        let anyMatches = false;

        for (let i = 0; i < this.indicatorsArray.length; i++) {
          const cardIdsNonNew = Array.from(queryResults[i * 2] || []).sort((a, b) => a - b);
          const cardIdsNew = Array.from(queryResults[i * 2 + 1] || []).sort((a, b) => a - b);

          const [cardIdsNonNewFiltered, cardIdsNewFiltered] = this.ankiConnectHelper.filterCards(
            cardIdsNonNew, cardIdsNew,
            maxNonNewOldest, maxNonNewLatest, maxNewLatest
          );

          idListsToFetch.push(cardIdsNonNewFiltered);
          idListsToFetch.push(cardIdsNewFiltered);

          const matched = (cardIdsNonNewFiltered.length > 0 || cardIdsNewFiltered.length > 0);
          hasMatches.push(matched);
          if (matched) {
            anyMatches = true;
          }
        }

        const indicatorCache = new IndicatorCache();
        if (!anyMatches) {
          jpmnCacheSet(similarWordsCardCache, key, indicatorCache, JPMN_SIMILAR_WORDS_CACHE_MAX);
          return;
        }

        const [cardsInfoLists, isNew] = await Promise.all([
          this.ankiConnectHelper.cardsInfoMany(idListsToFetch),
          this.ankiConnectHelper.cardIsNew(),
        ]);
        if (this.ankiConnectHelper.isStale()) {
          return;
        }

        for (let i = 0; i < this.indicatorsArray.length; i++) {
          if (!hasMatches[i]) {
            continue;
          }
          const indicatorInfo = this.indicatorsArray[i];
          logger.debug(`Same ${indicatorInfo.label} found. Creating indicator...`);
          const indicatorStr = this.buildString(cardsInfoLists[i * 2], cardsInfoLists[i * 2 + 1]);
          indicatorCache[indicatorInfo.label] = indicatorStr;
          this.renderIndicator(indicatorStr, indicatorInfo, isNew);
        }

        jpmnCacheSet(similarWordsCardCache, key, indicatorCache, JPMN_SIMILAR_WORDS_CACHE_MAX);
        this.addBrowseOnClick();
      } catch (err) {
        if (jpmnIsAbortError(err)) {
          return;
        }
        throw err;
      } finally {
        {% if "time-performance" in modules.keys() %}
        TIME_PERFORMANCE.stop(tpID, true);
        TIME_PERFORMANCE.reset(tpID);
        {% endif %}
      }
    }
  }

  return JPMNSameReadingIndicator;

})();

/// {% endset %}



/// {% set run %}

// Desktop runs immediately. A phone runs after AnkiConnect answers,
// so Kioku can use the same lookups and AnkiDroid stays quiet.
if ({{ utils.opt("modules", "word-indicators", "enabled") }}) {
  const epoch = jpmnCardEpoch;
  jpmnAnkiConnectReady({{ utils.opt("enable-ankiconnect-features") }}).then((ok) => {
    if (!ok || epoch !== jpmnCardEpoch) {
      return;
    }
    jpmnInstallTapTooltips();
    const sameReading = new JPMNSameReadingIndicator();
    const delay = {{ utils.opt("modules", "word-indicators", "load-delay") }};
    sameReading.runAfterDelay(delay);
  });
}

/// {% endset %}

