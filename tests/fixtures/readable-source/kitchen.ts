export interface DisplayField {
  readonly key: string;
  readonly title: string;
  readonly section: string;
  readonly description: string;
  readonly emptyText: string;
  readonly shortcut: string;
}

export const kitchenFields: readonly DisplayField[] = [
  {
    key: "recipe",
    title: "Recipe title",
    section: "Recipe",
    description: "Find this recipe in the binder",
    emptyText: "Untitled recipe",
    shortcut: "r",
  },
  {
    key: "bowl",
    title: "Mixing bowl",
    section: "Equipment",
    description: "Choose the bowl before combining ingredients",
    emptyText: "Any large bowl",
    shortcut: "b",
  },
  {
    key: "heat",
    title: "Oven setting",
    section: "Method",
    description: "Read the starting heat from the card",
    emptyText: "No oven needed",
    shortcut: "h",
  },
  {
    key: "fold",
    title: "Mixing instruction",
    section: "Method",
    description: "Describe how the mixture is folded",
    emptyText: "Stir gently",
    shortcut: "f",
  },
  {
    key: "pan",
    title: "Baking pan",
    section: "Equipment",
    description: "Select a pan of the correct shape",
    emptyText: "Pan unspecified",
    shortcut: "p",
  },
  {
    key: "serve",
    title: "Serving suggestion",
    section: "Recipe",
    description: "Describe how to present the finished dish",
    emptyText: "Serve warm",
    shortcut: "s",
  },
  {
    key: "chill",
    title: "Cooling step",
    section: "Method",
    description: "Record where to cool the dish",
    emptyText: "Cool on rack",
    shortcut: "c",
  },
  {
    key: "yield",
    title: "Recipe yield",
    section: "Recipe",
    description: "Show how many portions this makes",
    emptyText: "Portions undecided",
    shortcut: "y",
  },
  {
    key: "scale",
    title: "Kitchen scale",
    section: "Equipment",
    description: "Set out a scale for the dry ingredients",
    emptyText: "Use measuring cups",
    shortcut: "a",
  },
  {
    key: "finish",
    title: "Finishing touch",
    section: "Recipe",
    description: "Describe the final garnish",
    emptyText: "No garnish",
    shortcut: "g",
  },
];

export function sectionKeys(session: ReadonlySet<string>, section: string): string[] {
  return kitchenFields
    .filter(field => field.section === section)
    .filter(field => session.size === 0 || session.has(field.key))
    .map(field => field.key);
}

export function hintFor(key: string, tokenCount: number): string {
  const field = kitchenFields.find(entry => entry.key === key);
  if (!field) {
    return "";
  }
  return tokenCount === 0 ? field.emptyText : field.description;
}

export function roleCaption(role: string, key: string): string {
  const field = kitchenFields.find(entry => entry.key === key);
  if (role === "editor" && field) {
    return field.title + " [" + field.shortcut + "]";
  }
  return field?.title ?? "";
}

export function passwordLabel(locale: Record<string, string>): string {
  return locale.passwordLabel ?? "Password";
}
