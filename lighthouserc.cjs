// The speed budgets, read by Lighthouse CI (`make lighthouse`; ADR-0022).
// Lighthouse loads each page three times as a mid-range phone on slow 4G, and the middle result counts.
const site = process.env.LIGHTHOUSE_SITE;
const KB = 1024;

/**
 * One page's budget. The sizes are what is downloaded, so they are the same on any computer.
 * The two times depend on the computer too, so they only catch a page that has become much slower.
 */
function budget(path, { totalKB, scriptKB, blockedMs }) {
  const atMost = (maxNumericValue) => ["error", { maxNumericValue, aggregationMethod: "median" }];
  const full = ["error", { minScore: 1, aggregationMethod: "median" }];
  return {
    matchingUrlPattern: `^${site}${path}(\\?.*)?$`,
    assertions: {
      "resource-summary:total:size": atMost(totalKB * KB),
      "resource-summary:script:size": atMost(scriptKB * KB),
      // How far things jump about while the page loads. Google calls up to 0.1 good.
      "cumulative-layout-shift": atMost(0.05),
      // When the main content is showing, in ms. Google calls up to 2500 good.
      "largest-contentful-paint": atMost(2500),
      // How long the page is too busy to answer a tap, in ms.
      "total-blocking-time": atMost(blockedMs),
      "categories:accessibility": full,
      "categories:best-practices": full,
      "categories:seo": full,
    },
  };
}

module.exports = {
  ci: {
    collect: {
      // 990000 is the demo league (manage.py seed_demo_football). /about/me is Robin Sample's (seed_demo_about_me).
      url: [`${site}/`, `${site}/data?league=990000`, `${site}/about`, `${site}/about/me`],
      numberOfRuns: 3,
      settings: {
        // It only opens our own pages, and Chrome's sandbox doesn't work as root or in some containers.
        chromeFlags: "--headless=new --no-sandbox --no-proxy-server",
        onlyCategories: ["performance", "accessibility", "best-practices", "seo"],
      },
    },
    assert: {
      // First set a sixth to a quarter above what each page weighed. /data's scripts have less room since they
      // grew, and /about/me has about 3% (ADR-0022).
      assertMatrix: [
        budget("/", { totalKB: 150, scriptKB: 32, blockedMs: 300 }),
        // Its script plays out the rest of the season 5,000 times, which is most of the busy time.
        // Its scripts had 95 KB until they outgrew it (ADR-0022).
        budget("/data", { totalKB: 260, scriptKB: 99, blockedMs: 2000 }),
        budget("/about", { totalKB: 125, scriptKB: 30, blockedMs: 300 }),
        budget("/about/me", { totalKB: 125, scriptKB: 30, blockedMs: 300 }), // /about's, not set from its own weight (ADR-0022)
      ],
    },
  },
};
