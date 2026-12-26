// @ts-check
import { defineConfig } from "astro/config";
import { satteri } from "@astrojs/markdown-satteri";
import starlight from "@astrojs/starlight";
import starlightImageZoom from "starlight-image-zoom";
import { codeLineBreaks, japaneseLineBreaks } from "./src/plugins/line-breaks.mjs";

// Published with GitHub Pages at https://7rikazhexde.github.io/recslot/
export default defineConfig({
  site: "https://7rikazhexde.github.io",
  base: "/recslot",
  redirects: {
    "/getting-started/requirements": "/recslot/getting-started/overview/",
    "/ja/getting-started/requirements": "/recslot/ja/getting-started/overview/",
    "/reference/privacy": "/recslot/reference/privacy-policy/",
    "/ja/reference/privacy": "/recslot/ja/reference/privacy-policy/",
  },
  markdown: { processor: satteri({ hastPlugins: [codeLineBreaks, japaneseLineBreaks] }) },
  integrations: [
    starlight({
      title: "recslot",
      // Click an image (a screenshot) to see it full size.
      plugins: [starlightImageZoom()],
      // Adds the privacy links, the consent banner and the analytics behind it.
      components: { Footer: "./src/components/Footer.astro" },
      description:
        "Schedule screen recordings on Windows, macOS and Linux, then crop and resize them.",
      logo: { src: "./src/assets/recslot.png" },
      favicon: "/favicon.ico",
      customCss: [
        "./src/styles/tables.css",
        "./src/styles/images.css",
        "./src/styles/japanese.css",
      ],
      social: [
        { icon: "github", label: "GitHub", href: "https://github.com/7rikazhexde/recslot" },
      ],
      editLink: {
        baseUrl: "https://github.com/7rikazhexde/recslot/edit/main/docs/",
      },
      defaultLocale: "root",
      locales: {
        root: { label: "English", lang: "en" },
        ja: { label: "日本語", lang: "ja" },
      },
      sidebar: [
        {
          label: "Getting started",
          translations: { ja: "はじめに" },
          items: [
            { slug: "getting-started/overview" },
            { slug: "getting-started/installation" },
            { slug: "getting-started/recorders" },
          ],
        },
        {
          label: "GUI",
          items: [{ slug: "gui/overview" }, { slug: "gui/crop-and-resize" }, { slug: "gui/log" }],
        },
        {
          label: "CLI",
          items: [
            { slug: "cli/run" },
            { slug: "cli/stop-and-status" },
            { slug: "cli/show" },
            { slug: "cli/crop-and-resize" },
            { slug: "cli/detect-crop" },
          ],
        },
        {
          label: "Settings",
          translations: { ja: "設定" },
          items: [
            { slug: "settings/recording-folder" },
            { slug: "settings/config-file" },
            { slug: "settings/notifications" },
            { slug: "settings/discord-status" },
          ],
        },
        {
          label: "Reference",
          translations: { ja: "リファレンス" },
          items: [
            { slug: "reference/notes" },
            { slug: "reference/troubleshooting" },
            { slug: "reference/bug-report" },
            { slug: "reference/development" },
            { slug: "reference/privacy-policy" },
          ],
        },
      ],
    }),
  ],
});
