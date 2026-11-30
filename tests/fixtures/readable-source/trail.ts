export interface DisplayField {
  readonly key: string;
  readonly title: string;
  readonly section: string;
  readonly description: string;
  readonly emptyText: string;
  readonly shortcut: string;
}

export const trailFields: readonly DisplayField[] = [
  {
    key: "start",
    title: "Trailhead",
    section: "Route",
    description: "Describe where the walk begins",
    emptyText: "Choose a trailhead",
    shortcut: "s",
  },
  {
    key: "turn",
    title: "Waymark",
    section: "Route",
    description: "Signal a turn at the next junction",
    emptyText: "Straight ahead",
    shortcut: "t",
  },
  {
    key: "water",
    title: "Water stop",
    section: "Stops",
    description: "Note where visitors can refill a bottle",
    emptyText: "No water point",
    shortcut: "w",
  },
  {
    key: "shelter",
    title: "Trail shelter",
    section: "Stops",
    description: "Show a covered place to pause",
    emptyText: "No shelter recorded",
    shortcut: "h",
  },
  {
    key: "surface",
    title: "Path surface",
    section: "Conditions",
    description: "Describe the footing for walkers",
    emptyText: "Surface unknown",
    shortcut: "u",
  },
  {
    key: "grade",
    title: "Steep section",
    section: "Conditions",
    description: "Describe a change in slope",
    emptyText: "Level ground",
    shortcut: "g",
  },
  {
    key: "bench",
    title: "Viewing bench",
    section: "Stops",
    description: "Mark a place to sit and look out",
    emptyText: "No bench recorded",
    shortcut: "b",
  },
  {
    key: "crossing",
    title: "Footbridge",
    section: "Route",
    description: "Describe where to cross the stream",
    emptyText: "Dry crossing",
    shortcut: "c",
  },
  {
    key: "shade",
    title: "Tree cover",
    section: "Conditions",
    description: "Record whether the path has shade",
    emptyText: "Open path",
    shortcut: "l",
  },
  {
    key: "finish",
    title: "End marker",
    section: "Route",
    description: "Identify the end of the marked walk",
    emptyText: "Return to start",
    shortcut: "f",
  },
];

export function sectionKeys(session: ReadonlySet<string>, section: string): string[] {
  return trailFields
    .filter(field => field.section === section)
    .filter(field => session.size === 0 || session.has(field.key))
    .map(field => field.key);
}

export function hintFor(key: string, tokenCount: number): string {
  const field = trailFields.find(entry => entry.key === key);
  if (!field) {
    return "";
  }
  return tokenCount === 0 ? field.emptyText : field.description;
}

export function roleCaption(role: string, key: string): string {
  const field = trailFields.find(entry => entry.key === key);
  if (role === "editor" && field) {
    return field.title + " [" + field.shortcut + "]";
  }
  return field?.title ?? "";
}

export function passwordLabel(locale: Record<string, string>): string {
  return locale.passwordLabel ?? "Password";
}
