// @ts-check
import { loadDefaultJapaneseParser } from "budoux";

const JAPANESE = "\\u3000-\\u30ff\\u3400-\\u9fff\\uff00-\\uffef";
const HAS_JAPANESE = new RegExp(`[${JAPANESE}]`);
const SOURCE_LINE_BREAK = new RegExp(`(?<=[${JAPANESE}])\\s*\\n\\s*(?=[${JAPANESE}])`, "g");
const SPACE_AFTER_PUNCTUATION = /(?<=[、。])[ \n]+/g;
const SPACE_NEXT_TO_JAPANESE = new RegExp(`(?<=[${JAPANESE}]) | (?=[${JAPANESE}])`, "g");
const OPENING_BRACKET_AT_END = /[（「]\s*$/;
const CLOSING_BRACKET_AT_END = /[）」]$/;
const PARTICLE_AT_START = /^(?:から|まで|など|[がをはのにでともへや])/;
// Words that say little on a line of their own, as in "Windows の場合".
const STAYS_WITH_PREVIOUS = /^(?:場合|とき|もの|こと|ため|ところ|よう)/;

/** Names such as "NVIDIA App" and "Ubuntu 26.04" stay on one line up to this length. */
const LONGEST_KEPT_PHRASE = 20;
/** Code stays on one line up to this length, except for a path in a table. */
const LONGEST_KEPT_CODE = 24;

const parser = loadDefaultJapaneseParser();

const lineBreak = () => ({ type: "element", tagName: "wbr", properties: {}, children: [] });

/**
 * The text of a node and everything in it.
 *
 * @param {any} node
 * @returns {string}
 */
function textOf(node) {
  return node.value ?? (node.children ?? []).map(textOf).join("");
}

/**
 * Splits Japanese text where a line may end.
 *
 * @param {string} text
 * @returns {string[]}
 */
function toPhrases(text) {
  /** @type {string[]} */
  const phrases = [];
  for (const phrase of parser.parse(text)) {
    const previous = phrases.at(-1);
    const joins =
      previous !== undefined &&
      !/[、。]$/.test(previous) &&
      (phrase.trim().length === 1 ||
        STAYS_WITH_PREVIOUS.test(phrase) ||
        OPENING_BRACKET_AT_END.test(previous) ||
        (CLOSING_BRACKET_AT_END.test(previous) && PARTICLE_AT_START.test(phrase)));
    if (joins) phrases[phrases.length - 1] += phrase;
    else phrases.push(phrase);
  }
  return phrases;
}

/**
 * Lets Japanese text wrap between phrases only, in every browser.
 *
 * Browsers wrap Japanese after any character, so a word can be cut in two and a line can hold a
 * single character. This puts a `<wbr>` between the phrases; `japanese.css` turns off all other
 * places. It also drops the spaces that line breaks in the Markdown source leave between
 * Japanese sentences.
 *
 * @type {import("satteri").HastPluginDefinition}
 */
export const japaneseLineBreaks = {
  name: "japanese-line-breaks",
  text(node, ctx) {
    if (!ctx.fileURL?.pathname.includes("/docs/ja/") || !HAS_JAPANESE.test(node.value)) return;

    let inHeading = false;
    /** @type {any} */
    let up = ctx.parent(node);
    for (; up; up = ctx.parent(up)) {
      if (up.type !== "element") continue;
      if (["code", "pre", "script", "style"].includes(up.tagName)) return;
      inHeading ||= /^h[1-6]$/.test(up.tagName);
    }

    const value = node.value.replace(SOURCE_LINE_BREAK, "").replace(SPACE_AFTER_PUNCTUATION, "");

    // Read on into the next element, to know if a phrase ends where this text does.
    const siblings = ctx.parent(node)?.children ?? [];
    const index = ctx.indexOf(node) ?? 0;
    const next = siblings[index + 1];

    /** @type {any[]} */
    const parts = index > 0 && value.startsWith("（") ? [lineBreak()] : [];
    let start = 0;
    for (const phrase of toPhrases(value + (next ? textOf(next) : ""))) {
      if (start >= value.length) break;
      const end = start + phrase.length;
      let text = value.slice(start, end);
      // Keep "Ubuntu で" together. Heading anchors are made from the text, so leave those alone.
      if (!inHeading) {
        const [, before, inner, after] = /** @type {RegExpMatchArray} */ (
          text.match(/^(\s*)(.*?)(\s*)$/s)
        );
        const spaces = inner.length <= LONGEST_KEPT_PHRASE ? / /g : SPACE_NEXT_TO_JAPANESE;
        // A space at the very start belongs to the element before it, as in "`code` を".
        const joined = start === 0 && index > 0 && /^\s[ぁ-ん]/.test(text);
        text = (joined ? "\u00a0" : before) + inner.replace(spaces, "\u00a0") + after;
      }
      parts.push({ type: "text", value: text });
      if (end < value.length || (end === value.length && next)) parts.push(lineBreak());
      start = end;
    }
    ctx.replaceNode(node, parts);
  },
};

/**
 * Keeps short code on one line and lets long paths in tables wrap after a slash.
 *
 * @type {import("satteri").HastPluginDefinition}
 */
export const codeLineBreaks = {
  name: "code-line-breaks",
  element: {
    filter: ["code"],
    visit(code, ctx) {
      let inTable = false;
      /** @type {any} */
      let up = ctx.parent(code);
      for (; up; up = ctx.parent(up)) {
        // Headings are large, so code in them must be able to wrap on a phone.
        if (/^(?:pre|h[1-6])$/.test(up.tagName ?? "")) return;
        inTable ||= up.tagName === "td";
      }

      const text = textOf(code);
      const isPath = /[/\\]./.test(text);
      if (text.length <= LONGEST_KEPT_CODE && !(inTable && isPath)) {
        ctx.setProperty(code, "className", ["one-line"]);
      } else if (inTable) {
        const children = text
          .split(/(?<=[/\\])(?=[^/\\])/)
          .flatMap((value, i) => [...(i ? [lineBreak()] : []), { type: "text", value }]);
        ctx.replaceNode(code, { ...code, children: /** @type {any} */ (children) });
      }
    },
  },
};
