import type { ComponentChildren } from "preact";
import { address, asset, LICENSE, PURPOSE, REPOSITORY, source, TITLE } from "../site.ts";

const LOGO = { width: 116, height: 24 };

const Logo = () => (
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset={asset("logo-on-dark.svg")} />
    <img src={asset("logo-on-light.svg")} alt="Pannier" {...LOGO} />
  </picture>
);

const PAGES = [
  { path: "/how-it-works", name: "How it works" },
  { path: "/docs", name: "Documentation" },
];

const Links = ({ path }: { path: string }) =>
  PAGES.map((page) => (
    <li key={page.path}>
      <a
        href={page.path}
        data-name={page.name}
        aria-current={page.path === path ? "page" : undefined}
      >
        {page.name}
      </a>
    </li>
  ));

/** GitHub's own mark: "mark-github" of Octicons, MIT, github.com/primer/octicons. Do not redraw it. */
const GitHub = () => (
  <a class="github" href={REPOSITORY} aria-label="View GitHub repository">
    <svg viewBox="0 0 24 24" width="22" height="22" aria-hidden="true">
      <path d="M10.226 17.284c-2.965-.36-5.054-2.493-5.054-5.256 0-1.123.404-2.336 1.078-3.144-.292-.741-.247-2.314.09-2.965.898-.112 2.111.36 2.83 1.01.853-.269 1.752-.404 2.853-.404 1.1 0 1.999.135 2.807.382.696-.629 1.932-1.1 2.83-.988.315.606.36 2.179.067 2.942.72.854 1.101 2 1.101 3.167 0 2.763-2.089 4.852-5.098 5.234.763.494 1.28 1.572 1.28 2.807v2.336c0 .674.561 1.056 1.235.786 4.066-1.55 7.255-5.615 7.255-10.646C23.5 6.188 18.334 1 11.978 1 5.62 1 .5 6.188.5 12.545c0 4.986 3.167 9.12 7.435 10.669.606.225 1.19-.18 1.19-.786V20.63a2.9 2.9 0 0 1-1.078.224c-1.483 0-2.359-.808-2.987-2.313-.247-.607-.517-.966-1.034-1.033-.27-.023-.359-.135-.359-.27 0-.27.45-.471.898-.471.652 0 1.213.404 1.797 1.235.45.651.921.943 1.483.943.561 0 .92-.202 1.437-.719.382-.381.674-.718.944-.943" />
    </svg>
    <span class="tip">View GitHub repository</span>
  </a>
);

function Header({ path }: { path: string }) {
  return (
    <header class="top">
      <div class="wide">
        <a class="logo" href="/" aria-current={path === "/" ? "page" : undefined}>
          <Logo />
        </a>
        <nav aria-label="Main">
          <ul class="links">
            <Links path={path} />
          </ul>
          <GitHub />
          <details class="menu">
            <summary>Menu</summary>
            <ul>
              <Links path={path} />
            </ul>
          </details>
        </nav>
      </div>
    </header>
  );
}

function Footer() {
  return (
    <footer class="foot">
      <div class="wide">
        <p>
          Independent and open source, <a href={source("LICENSE")}>{LICENSE} license</a>
        </p>
        <p>Not endorsed by the AI tools named here</p>
      </div>
    </footer>
  );
}

type Props = {
  /** For links that are shared. The tab of the browser always says only the name of the product. */
  title?: string;
  description: string;
  path: string;
  /** Not for search engines. */
  hidden?: boolean;
  children: ComponentChildren;
};

export function Layout({ title, description, path, hidden, children }: Props) {
  const data = {
    "@context": "https://schema.org",
    "@type": "SoftwareSourceCode",
    name: TITLE,
    description,
    codeRepository: REPOSITORY,
    license: "https://opensource.org/license/mit",
    programmingLanguage: ["Python", "TypeScript"],
  };
  return (
    <html lang="en">
      <head>
        <meta charset="utf-8" />
        <meta name="viewport" content="width=device-width, initial-scale=1" />
        <title>{TITLE}</title>
        <meta name="description" content={description} />
        {hidden ? (
          <meta name="robots" content="noindex" />
        ) : (
          <link rel="canonical" href={address(path)} />
        )}
        <meta name="color-scheme" content="light dark" />
        <meta name="theme-color" content="#ffffff" media="(prefers-color-scheme: light)" />
        <meta name="theme-color" content="#1f2221" media="(prefers-color-scheme: dark)" />
        <meta property="og:type" content="website" />
        <meta property="og:site_name" content={TITLE} />
        <meta property="og:title" content={title ?? TITLE} />
        <meta property="og:description" content={description} />
        <meta property="og:url" content={address(path)} />
        <meta property="og:image" content={address(asset("og.png"))} />
        <meta property="og:image:width" content="1200" />
        <meta property="og:image:height" content="630" />
        <meta property="og:image:alt" content={`${TITLE}. ${PURPOSE}.`} />
        <meta name="twitter:card" content="summary_large_image" />
        <link rel="icon" href={asset("favicon.ico")} sizes="16x16 32x32 48x48" />
        <link rel="icon" href={asset("icon.svg")} type="image/svg+xml" />
        <link rel="apple-touch-icon" href={asset("icon-512.png")} />
        <link rel="preload" href={asset("font")} as="font" type="font/woff2" crossorigin="" />
        <link rel="stylesheet" href={asset("site.css")} />
        <script type="module" src={asset("page.js")} />
        {path === "/" ? (
          <script
            type="application/ld+json"
            dangerouslySetInnerHTML={{ __html: JSON.stringify(data).replaceAll("<", "\\u003c") }}
          />
        ) : null}
      </head>
      <body>
        <a class="skip" href="#content">
          Skip to content
        </a>
        <Header path={path} />
        <main id="content" tabIndex={-1}>
          {children}
        </main>
        <Footer />
      </body>
    </html>
  );
}
