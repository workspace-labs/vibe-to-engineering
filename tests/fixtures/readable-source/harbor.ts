export interface DisplayField {
  readonly key: string;
  readonly title: string;
  readonly section: string;
  readonly description: string;
  readonly emptyText: string;
  readonly shortcut: string;
}

export const harborFields: readonly DisplayField[] = [
  {
    key: "pier",
    title: "Pier name",
    section: "Location",
    description: "Identify the landing used by the boat",
    emptyText: "Choose a pier",
    shortcut: "p",
  },
  {
    key: "berth",
    title: "Berth marker",
    section: "Location",
    description: "Read the marker at the mooring place",
    emptyText: "Berth unspecified",
    shortcut: "b",
  },
  {
    key: "flag",
    title: "Signal flag",
    section: "Display",
    description: "Identify which flag belongs on the mast",
    emptyText: "No flag selected",
    shortcut: "f",
  },
  {
    key: "watch",
    title: "Watch note",
    section: "People",
    description: "Show who is on the next watch",
    emptyText: "Watch unassigned",
    shortcut: "w",
  },
  {
    key: "lamp",
    title: "Pier lamp",
    section: "Display",
    description: "Find the lamp shown on the sketch",
    emptyText: "No lamp marked",
    shortcut: "l",
  },
  {
    key: "locker",
    title: "Locker label",
    section: "Storage",
    description: "Locate the box for shared supplies",
    emptyText: "No locker selected",
    shortcut: "k",
  },
  {
    key: "rope",
    title: "Line basket",
    section: "Storage",
    description: "Mark the basket used for loose line",
    emptyText: "Use any basket",
    shortcut: "r",
  },
  {
    key: "bell",
    title: "Bell cue",
    section: "Display",
    description: "Describe the bell at shift change",
    emptyText: "Silent changeover",
    shortcut: "e",
  },
  {
    key: "chart",
    title: "Harbor chart",
    section: "Location",
    description: "Find the current sketch in the chart box",
    emptyText: "No chart filed",
    shortcut: "c",
  },
  {
    key: "crew",
    title: "Crew list",
    section: "People",
    description: "Show the names expected at this pier",
    emptyText: "List pending",
    shortcut: "a",
  },
];

export function sectionKeys(session: ReadonlySet<string>, section: string): string[] {
  return harborFields
    .filter(field => field.section === section)
    .filter(field => session.size === 0 || session.has(field.key))
    .map(field => field.key);
}

export function hintFor(key: string, tokenCount: number): string {
  const field = harborFields.find(entry => entry.key === key);
  if (!field) {
    return "";
  }
  return tokenCount === 0 ? field.emptyText : field.description;
}

export function roleCaption(role: string, key: string): string {
  const field = harborFields.find(entry => entry.key === key);
  if (role === "editor" && field) {
    return field.title + " [" + field.shortcut + "]";
  }
  return field?.title ?? "";
}

export function passwordLabel(locale: Record<string, string>): string {
  return locale.passwordLabel ?? "Password";
}
