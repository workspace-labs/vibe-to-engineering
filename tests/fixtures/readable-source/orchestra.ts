export interface DisplayField {
  readonly key: string;
  readonly title: string;
  readonly section: string;
  readonly description: string;
  readonly emptyText: string;
  readonly shortcut: string;
}

export const orchestraFields: readonly DisplayField[] = [
  {
    key: "section",
    title: "Section name",
    section: "Seating",
    description: "Group musicians by instrument",
    emptyText: "No section assigned",
    shortcut: "s",
  },
  {
    key: "stand",
    title: "Music stand",
    section: "Seating",
    description: "Tell players which stand to share",
    emptyText: "Free seating",
    shortcut: "t",
  },
  {
    key: "part",
    title: "Score part",
    section: "Score",
    description: "Identify the printed part needed",
    emptyText: "Part undecided",
    shortcut: "p",
  },
  {
    key: "bowing",
    title: "Bowing marks",
    section: "Score",
    description: "Agree on the direction of each stroke",
    emptyText: "Use printed marks",
    shortcut: "b",
  },
  {
    key: "solo",
    title: "Solo cue",
    section: "Playing",
    description: "Prepare the solo player for an entry",
    emptyText: "No solo cue",
    shortcut: "c",
  },
  {
    key: "tuning",
    title: "Tuning note",
    section: "Playing",
    description: "Record the requested reference note",
    emptyText: "Concert pitch",
    shortcut: "u",
  },
  {
    key: "desk",
    title: "Desk partner",
    section: "Seating",
    description: "Place two musicians together",
    emptyText: "No partner listed",
    shortcut: "d",
  },
  {
    key: "rest",
    title: "Rest length",
    section: "Score",
    description: "Count the empty measures before an entry",
    emptyText: "Read the score",
    shortcut: "r",
  },
  {
    key: "tempo",
    title: "Opening tempo",
    section: "Playing",
    description: "Describe the starting pace",
    emptyText: "Use conductor cue",
    shortcut: "m",
  },
  {
    key: "encore",
    title: "Encore title",
    section: "Playing",
    description: "Keep the optional final piece ready",
    emptyText: "No encore selected",
    shortcut: "e",
  },
];

export function sectionKeys(session: ReadonlySet<string>, section: string): string[] {
  return orchestraFields
    .filter(field => field.section === section)
    .filter(field => session.size === 0 || session.has(field.key))
    .map(field => field.key);
}

export function hintFor(key: string, tokenCount: number): string {
  const field = orchestraFields.find(entry => entry.key === key);
  if (!field) {
    return "";
  }
  return tokenCount === 0 ? field.emptyText : field.description;
}

export function roleCaption(role: string, key: string): string {
  const field = orchestraFields.find(entry => entry.key === key);
  if (role === "editor" && field) {
    return field.title + " [" + field.shortcut + "]";
  }
  return field?.title ?? "";
}

export function passwordLabel(locale: Record<string, string>): string {
  return locale.passwordLabel ?? "Password";
}
