/** What the extension knows about one website. Each adapter is a file of its own and knows nothing
 *  about packs, the panel or the other adapters. */
export interface Site {
  id: string;
  name: string;
  /** The only origin that the adapter works on, and the only one that permission is asked for. */
  origin: string;
  /** Where the message box is, best known first. Each must find exactly one visible box, or the next
   *  one is tried. If none does, there is no message box: settings, feedback, projects and documents
   *  have text fields too, so being the only one on a page says nothing. Each place must therefore
   *  name something that only the message box has. */
  composers: string[];
  /** Boxes inside these are never the message box, such as an old message that is being edited. */
  ignore: string;
}

export const isOn = (site: Site, address: string): boolean => address.startsWith(`${site.origin}/`);
