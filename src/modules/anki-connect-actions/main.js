
/// {% set globals %}

var JPMN_IS_NEW_CARD_CACHE_MAX = 500;
var JPMN_CARDS_INFO_CACHE_MAX = 500;
var JPMN_CARD_QUERY_CACHE_MAX = 500;
var JPMN_CARD_ID_CACHE_MAX = 500;
var JPMN_SIMILAR_WORDS_CACHE_MAX = 200;
var JPMN_KANJI_HOVER_CACHE_MAX = 300;
var JPMN_KANJI_HOVER_CARD_CACHE_MAX = 200;

// note that this cache will NOT respect card review undos,
// but that should be a niche enough case to not warrent caching.
// maps cacheKey -> bool
var isNewCardCache = (typeof isNewCardCache !== "undefined" && isNewCardCache instanceof Map) ? isNewCardCache : new Map();

// maps card_id -> stripped card info retrieved by AnkiConnect
var cardsInfoCache = (typeof cardsInfoCache !== "undefined" && cardsInfoCache instanceof Map) ? cardsInfoCache : new Map();

// maps query_str -> [card ids]
var cardQueryCache = (typeof cardQueryCache !== "undefined" && cardQueryCache instanceof Map) ? cardQueryCache : new Map();

// maps key.sentence -> card id
var cardIdCache = (typeof cardIdCache !== "undefined" && cardIdCache instanceof Map) ? cardIdCache : new Map();

// persists across card flips outside the per-card IIFE; caches only successful probes
var jpmnAnkiConnectProbe = (typeof jpmnAnkiConnectProbe !== "undefined" && jpmnAnkiConnectProbe !== null && typeof jpmnAnkiConnectProbe === "object")
  ? jpmnAnkiConnectProbe
  : { ok: false, inFlight: null, lastFailureAt: 0 };

var jpmnCardEpoch = (typeof jpmnCardEpoch === "number" ? jpmnCardEpoch : 0) + 1;
var jpmnActiveXhrs = (typeof jpmnActiveXhrs !== "undefined" && jpmnActiveXhrs instanceof Set) ? jpmnActiveXhrs : new Set();
var jpmnActiveTimers = (typeof jpmnActiveTimers !== "undefined" && jpmnActiveTimers instanceof Set) ? jpmnActiveTimers : new Set();

function jpmnCancelPendingWork() {
  for (const timerId of jpmnActiveTimers) {
    clearTimeout(timerId);
  }
  jpmnActiveTimers.clear();

  const xhrs = Array.from(jpmnActiveXhrs);
  jpmnActiveXhrs.clear();
  for (const xhr of xhrs) {
    try {
      xhr.abort();
    } catch (e) {
      // ignore abort errors on already-finished XHRs
    }
  }
}

function jpmnSetCardTimeout(fn, delay, epoch) {
  const timerId = setTimeout(() => {
    jpmnActiveTimers.delete(timerId);
    if (epoch === jpmnCardEpoch) {
      fn();
    }
  }, delay);
  jpmnActiveTimers.add(timerId);
  return timerId;
}

function jpmnCacheGet(cache, key) {
  if (!cache.has(key)) {
    return undefined;
  }
  const value = cache.get(key);
  cache.delete(key);
  cache.set(key, value);
  return value;
}

function jpmnCacheSet(cache, key, value, maxSize) {
  if (cache.has(key)) {
    cache.delete(key);
  }
  cache.set(key, value);
  while (cache.size > maxSize) {
    const oldestKey = cache.keys().next().value;
    cache.delete(oldestKey);
  }
}

function jpmnCreateAbortError() {
  const err = new Error("AnkiConnect request cancelled.");
  err.jpmnAborted = true;
  return err;
}

function jpmnIsAbortError(err) {
  return !!(err && err.jpmnAborted);
}

jpmnCancelPendingWork();

/// {% endset %}



/// {% set functions %}

const JPMNAnkiConnectActions = (() => {

  const logger = new JPMNLogger("anki-connect-actions");
  const JPMN_ANKICONNECT_TIMEOUT_MS = 5000;
  const USED_CARD_FIELDS = [
    "WordReading",
    "PAPositions",
    "AJTWordPitch",
    "PAOverride",
    "PAOverrideText",
    "Sentence",
  ];

  function constructFindCardAction(query) {
    return {
      "action": "findCards",
      "params": {
        "query": query,
      }
    }
  }

  function stripCardInfo(card) {
    const srcFields = (card && card.fields) ? card.fields : {};
    const fields = {};
    for (const fieldName of USED_CARD_FIELDS) {
      const fieldObj = srcFields[fieldName];
      fields[fieldName] = {
        value: (fieldObj && typeof fieldObj.value === "string") ? fieldObj.value : "",
      };
    }
    return {
      cardId: card ? card.cardId : undefined,
      fields,
    };
  }

  const keyHTML = document.getElementById("hidden_key").innerHTML;
  const sentenceHTML = document.getElementById("hidden_sentence").innerHTML;
  const cacheKey = `${keyHTML}.${sentenceHTML}`;

  // Shared across all JPMNAnkiConnectActions instances on the same card side
  // so concurrent callers never stampede cardIsNew().
  let isNewCardLocalPromise = null;


  class JPMNAnkiConnectActions {
    constructor() {
      this.cardEpoch = jpmnCardEpoch;
    }

    isStale() {
      return this.cardEpoch !== jpmnCardEpoch;
    }

    // https://github.com/FooSoft/anki-connect#javascript
    invoke(action, params={}, timeoutMs=JPMN_ANKICONNECT_TIMEOUT_MS) {
      if (this.isStale()) {
        return Promise.reject(jpmnCreateAbortError());
      }
      const version = 6;
      const requestEpoch = this.cardEpoch;
      return new Promise((resolve, reject) => {
        const xhr = new XMLHttpRequest();
        const cleanup = () => {
          jpmnActiveXhrs.delete(xhr);
        };
        xhr.timeout = timeoutMs;
        jpmnActiveXhrs.add(xhr);

        xhr.addEventListener('abort', () => {
          cleanup();
          reject(jpmnCreateAbortError());
        });
        xhr.addEventListener('timeout', () => {
          cleanup();
          reject('AnkiConnect request timed out.');
        });
        xhr.addEventListener('error', () => {
          cleanup();
          reject('AnkiConnect failed to issue request.');
        });
        xhr.addEventListener('load', () => {
          cleanup();
          if (requestEpoch !== jpmnCardEpoch) {
            reject(jpmnCreateAbortError());
            return;
          }
          try {
            const response = JSON.parse(xhr.responseText);
            if (Object.getOwnPropertyNames(response).length != 2) {
              throw 'response has an unexpected number of fields';
            }
            if (!response.hasOwnProperty('error')) {
              throw 'response is missing required error field';
            }
            if (!response.hasOwnProperty('result')) {
              throw 'response is missing required result field';
            }
            if (response.error) {
              throw response.error;
            }
            resolve(response.result);
          } catch (e) {
            reject(e);
          }
        });

        xhr.open('POST', 'http://127.0.0.1:8765');
        xhr.send(JSON.stringify({action, version, params}));
      });
    }

    async multi(actions) {
      if (!actions || actions.length === 0) {
        return [];
      }
      return await this.invoke("multi", {"actions": actions});
    }


    filterCards(nonNewCardIds, newCardIds, maxNonNewOldest, maxNonNewLatest, maxNewLatest) {
      const max = maxNonNewOldest + maxNonNewLatest + maxNewLatest;
      if (nonNewCardIds.length + newCardIds.length <= max) {
        return [nonNewCardIds, newCardIds];
      }

      // adjusts for when there can be other cards that can fit the space
      // for example, 6 old & 0 new, or 0 old & 6 new
      if (newCardIds.length < maxNewLatest) {
        let diff = (maxNewLatest - newCardIds.length);
        maxNonNewOldest += Math.floor(diff/2);
        maxNonNewLatest += Math.floor(diff/2) + diff%2;
      }
      if (nonNewCardIds.length < (maxNonNewOldest + maxNonNewLatest)) {
        maxNewLatest += ((maxNonNewOldest + maxNonNewLatest) - nonNewCardIds.length);
      }

      // non new: gets the earliest and latest
      let nonNewResultIds = []
      if (nonNewCardIds.length > maxNonNewOldest + maxNonNewLatest) {
        nonNewResultIds = [
          ...nonNewCardIds.slice(0, maxNonNewOldest), // earliest
          ...nonNewCardIds.slice(-maxNonNewLatest, nonNewCardIds.length), // latest
        ];
      } else {
        nonNewResultIds = [...nonNewCardIds];
      }

      let newResultIds = newCardIds.slice(0, maxNewLatest);
      logger.debug(`(${maxNonNewOldest}, ${maxNonNewLatest}, ${maxNewLatest}) -> (${nonNewResultIds.length}, ${newResultIds.length})`, 2);

      return [nonNewResultIds, newResultIds];
    }


    /* Escapes the string to be used in Anki-Connect queries */
    escapeStr(s) {
      return s.replace(/\\/g, '\\\\').replace(/"/g, '\\"');
    }


    async query(queryStr, cache=true) {
      logger.debug("Attempting query: `" + queryStr + "`", 1);
      if (cache && cardQueryCache.has(queryStr)) {
        logger.debug(`Using cached query result for ${queryStr}`, 2);
        return Array.from(jpmnCacheGet(cardQueryCache, queryStr));
      }

      const cardIds = await this.invoke("findCards", {"query": queryStr});
      if (cache && !this.isStale()) {
        jpmnCacheSet(cardQueryCache, queryStr, Array.from(cardIds), JPMN_CARD_QUERY_CACHE_MAX);
      }
      return Array.from(cardIds);
    }

    async queryMany(queryStrList, cache=true) {
      if (!queryStrList || queryStrList.length === 0) {
        return [];
      }

      const results = new Array(queryStrList.length);
      const actions = [];
      const missingQueries = [];
      const missingMap = new Map();

      for (let i = 0; i < queryStrList.length; i++) {
        const queryStr = queryStrList[i];
        logger.debug("Attempting query: `" + queryStr + "`", 1);
        if (cache && cardQueryCache.has(queryStr)) {
          logger.debug(`Using cached query result for ${queryStr}`, 2);
          results[i] = Array.from(jpmnCacheGet(cardQueryCache, queryStr));
        } else {
          let indices = missingMap.get(queryStr);
          if (!indices) {
            indices = [];
            missingMap.set(queryStr, indices);
            missingQueries.push(queryStr);
            actions.push(constructFindCardAction(queryStr));
          }
          indices.push(i);
        }
      }

      if (actions.length > 0) {
        const batchResults = await this.multi(actions);
        const canCache = cache && !this.isStale() && Array.isArray(batchResults);
        for (let i = 0; i < missingQueries.length; i++) {
          const queryStr = missingQueries[i];
          const rawIds = Array.isArray(batchResults) ? batchResults[i] : undefined;
          const validIds = Array.isArray(rawIds);
          const ids = validIds ? rawIds : [];
          if (canCache && validIds) {
            jpmnCacheSet(cardQueryCache, queryStr, Array.from(ids), JPMN_CARD_QUERY_CACHE_MAX);
          }
          const indices = missingMap.get(queryStr);
          for (let k = 0; k < indices.length; k++) {
            results[indices[k]] = Array.from(ids);
          }
        }
      }

      return results;
    }

    async cardsInfo(cardIds, cache=true) {
      if (!cardIds || cardIds.length === 0) {
        return [];
      }

      if (!cache) {
        const rawInfo = await this.invoke("cardsInfo", {"cards": cardIds});
        return rawInfo.map((info) => stripCardInfo(info));
      }

      const result = new Array(cardIds.length);
      const searchCards = [];
      const missingMap = new Map();

      for (let i = 0; i < cardIds.length; i++) {
        const cid = cardIds[i];
        if (cardsInfoCache.has(cid)) {
          logger.debug(`Using cached cardsInfo result for ${cid}`, 2);
          result[i] = jpmnCacheGet(cardsInfoCache, cid);
        } else {
          let indices = missingMap.get(cid);
          if (!indices) {
            indices = [];
            missingMap.set(cid, indices);
            searchCards.push(cid);
          }
          indices.push(i);
        }
      }

      if (searchCards.length > 0) {
        const fetchedInfo = await this.invoke("cardsInfo", {"cards": searchCards});
        const canCache = !this.isStale() && Array.isArray(fetchedInfo);
        for (let i = 0; i < searchCards.length; i++) {
          const cid = searchCards[i];
          const rawCard = Array.isArray(fetchedInfo) ? fetchedInfo[i] : undefined;
          const stripped = stripCardInfo(rawCard);
          if (canCache && rawCard && rawCard.cardId !== undefined) {
            jpmnCacheSet(cardsInfoCache, cid, stripped, JPMN_CARDS_INFO_CACHE_MAX);
          }
          const indices = missingMap.get(cid);
          for (let k = 0; k < indices.length; k++) {
            result[indices[k]] = stripped;
          }
        }
      }

      return result;
    }

    async cardsInfoMany(idLists, cache=true) {
      if (!idLists || idLists.length === 0) {
        return [];
      }

      const uniqueIds = [];
      const seen = new Set();
      for (const idList of idLists) {
        if (!idList) {
          continue;
        }
        for (const cid of idList) {
          if (!seen.has(cid)) {
            seen.add(cid);
            uniqueIds.push(cid);
          }
        }
      }

      if (uniqueIds.length === 0) {
        return idLists.map(() => []);
      }

      const fetched = await this.cardsInfo(uniqueIds, cache);
      const byId = new Map();
      for (let i = 0; i < uniqueIds.length; i++) {
        byId.set(uniqueIds[i], fetched[i]);
      }

      return idLists.map((idList) => (idList ? idList.map((cid) => byId.get(cid)) : []));
    }

    async queryAndCardsInfo(queryStr, cacheQuery=true, cacheCardInfo=true) {
      let cardIds = await this.query(queryStr, cacheQuery);
      return await this.cardsInfo(cardIds, cacheCardInfo);
    }

    async cardIsNew() {
      if (this.isStale()) {
        return false;
      }

      // refreshes on every new check, b/c one cannot assume that a card stays new
      if (isNewCardCache.has(cacheKey) && !jpmnCacheGet(isNewCardCache, cacheKey)) {
        logger.debug("Key in new card cache and is not new.");
        return false;
      }

      if (isNewCardLocalPromise !== null) {
        return isNewCardLocalPromise;
      }
      logger.debug("Testing for new card...", 2);

      const cardTypeName = '{{ NOTE_FILES("templates", note.card_type, "name").item() }}';
      const query = `is:new ${this.getKeySentQuery()} "card:${cardTypeName}"`;
      const pending = this.query(query, /*cache=*/false).then((result) => {
        if (this.isStale()) {
          return false;
        }
        const isNew = (result.length > 0);
        logger.debug(`is new: query: ${query}, result: ${result}, isNew: ${isNew}`, 1);
        jpmnCacheSet(isNewCardCache, cacheKey, isNew, JPMN_IS_NEW_CARD_CACHE_MAX);
        return isNew;
      }, (err) => {
        if (isNewCardLocalPromise === pending) {
          isNewCardLocalPromise = null;
        }
        if (jpmnIsAbortError(err)) {
          return false;
        }
        throw err;
      });
      isNewCardLocalPromise = pending;
      return pending;
    }

    getKeySentQuery() {
      let keyText = this.escapeStr(keyHTML);
      let sentenceSearch = this.escapeStr(sentenceHTML);
      let query = `"Key:${keyText}" "Sentence:${sentenceSearch}"`
      return query;
    }

    /*
     * Attempts to get the displayed card using the combination of the key and sentence.
     *
     * This function makes no assumption that the Key field is unique,
     * and was in fact made specifically to get the card even if the Key field is not unique.
     *
     * Returns 0 if cannot find the displayed card
     */
    async _getDisplayedCardId() {
      //let currentCard = null;
      //let validErrMsg = "Gui review is not currently active.";

      //try {
      //  currentCard = await this.invoke("guiCurrentCard");
      //} catch (error) {
      //  // the error is apparently a string?
      //  if (error !== validErrMsg) {
      //    throw error;
      //  }
      //}

      //if (currentCard !== null) {
      //  return currentCard.cardId;
      //}

      const cardTypeName = '{{ NOTE_FILES("templates", note.card_type, "name").item() }}';
      const noteName = '{{ NOTE_FILES("model-name").item() }}';

      let cachable = true;

      let keyText = this.escapeStr(keyHTML);
      let sentenceSearch = this.escapeStr(sentenceHTML);

      // query with sentence and key
      let query = `"Key:${keyText}" "Sentence:${sentenceSearch}" "card:${cardTypeName}" "note:${noteName}"`;
      let result = await this.query(query);

      if (result.length >= 1) {
        if (result.length >= 2) {
          logger.warn("Found multiple cards with the same Key and Sentence."); // why
          cachable = false;
        }
        return [result[0], cachable];
      }
      cachable = false;

      // last try query (why would this not work)
      query = `"Key:${keyText}" "card:${cardTypeName}" "note:${noteName}"`;
      result = await this.query(query);

      if (result.length >= 1) {
        if (result.length >= 2) {
          logger.warn("Found multiple cards with the same Key.");
        }
        return [result[0], cachable];
      }

      // result.length === 0
      logger.warn("Cannot get displayed card ID.");
      return [0, cachable];

    }

    async getDisplayedCardId() {
      if (cardIdCache.has(cacheKey)) {
        return jpmnCacheGet(cardIdCache, cacheKey);
      }

      const [cid, cachable] = await this._getDisplayedCardId();
      if (cachable && !this.isStale()) {
        jpmnCacheSet(cardIdCache, cacheKey, cid, JPMN_CARD_ID_CACHE_MAX);
      }
      return cid;
    }


  }

  return JPMNAnkiConnectActions;

})();

{% include "modules/anki-connect-actions/probe.js" %}

/// {% endset %}

