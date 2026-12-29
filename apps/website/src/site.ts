/** Facts that more than one page uses. */

export const REPOSITORY = "https://github.com/rly09/TokenLess";
export const LICENSE = "MIT";
export const TITLE = "Pannier";
/** What Pannier is for, in one sentence. The start page and the picture for links use it. */
export const PURPOSE = "Bring your project with you when you change AI tools";

/** A file or folder of the repository on GitHub. A test checks that each one exists. */
export const source = (path: string) =>
  `${REPOSITORY}/${path.endsWith("/") ? "tree" : "blob"}/main/${path.replace(/\/$/, "")}`;

export type Site = { files: Record<string, string>; url: string };
let site: Site = { files: {}, url: "" };
export const use = (next: Site) => {
  site = next;
};
export const address = (path: string) => site.url + path;

/** The published name of a file, for example of a picture. */
export function asset(name: string): string {
  const found = site.files[name];
  if (!found) throw new Error(`There is no file ${name}`);
  return found;
}
