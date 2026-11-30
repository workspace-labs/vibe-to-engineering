export interface DisplayField {
  readonly key: string;
  readonly title: string;
  readonly section: string;
  readonly description: string;
  readonly emptyText: string;
  readonly shortcut: string;
}

export const printshopFields: readonly DisplayField[] = [
  {
    key: "stock",
    title: "Paper stock",
    section: "Paper",
    description: "Choose paper for the next impression",
    emptyText: "Plain paper",
    shortcut: "p",
  },
  {
    key: "ink",
    title: "Ink color",
    section: "Press",
    description: "Select a color for the roller",
    emptyText: "Black ink",
    shortcut: "i",
  },
  {
    key: "plate",
    title: "Plate name",
    section: "Press",
    description: "Find the mounted printing plate",
    emptyText: "Plate unassigned",
    shortcut: "l",
  },
  {
    key: "trim",
    title: "Trim edge",
    section: "Finish",
    description: "Show the cut edge of the finished sheet",
    emptyText: "No trim mark",
    shortcut: "t",
  },
  {
    key: "fold",
    title: "Folding order",
    section: "Finish",
    description: "Keep folded panels in reading order",
    emptyText: "Single sheet",
    shortcut: "f",
  },
  {
    key: "grain",
    title: "Grain direction",
    section: "Paper",
    description: "Align the grain with the planned fold",
    emptyText: "Grain undetermined",
    shortcut: "g",
  },
  {
    key: "proof",
    title: "Proof label",
    section: "Press",
    description: "Distinguish the trial impression",
    emptyText: "First proof",
    shortcut: "o",
  },
  {
    key: "stack",
    title: "Drying stack",
    section: "Finish",
    description: "Find a place to leave printed sheets",
    emptyText: "No stack selected",
    shortcut: "d",
  },
  {
    key: "weight",
    title: "Sheet weight",
    section: "Paper",
    description: "Choose stock with the right stiffness",
    emptyText: "Standard stock",
    shortcut: "w",
  },
  {
    key: "margin",
    title: "Gripper margin",
    section: "Press",
    description: "Keep room for the press to hold the sheet",
    emptyText: "Standard margin",
    shortcut: "m",
  },
];

export function sectionKeys(session: ReadonlySet<string>, section: string): string[] {
  return printshopFields
    .filter(field => field.section === section)
    .filter(field => session.size === 0 || session.has(field.key))
    .map(field => field.key);
}

export function hintFor(key: string, tokenCount: number): string {
  const field = printshopFields.find(entry => entry.key === key);
  if (!field) {
    return "";
  }
  return tokenCount === 0 ? field.emptyText : field.description;
}

export function roleCaption(role: string, key: string): string {
  const field = printshopFields.find(entry => entry.key === key);
  if (role === "editor" && field) {
    return field.title + " [" + field.shortcut + "]";
  }
  return field?.title ?? "";
}

export function passwordLabel(locale: Record<string, string>): string {
  return locale.passwordLabel ?? "Password";
}
