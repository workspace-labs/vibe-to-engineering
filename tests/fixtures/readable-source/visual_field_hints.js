export const fieldHints = [
  {
    key: "title",
    fieldType: "text",
    label: "Page title",
    role: "author",
    exampleText: "Morning observations",
  },
  {
    key: "summary",
    fieldType: "multiline",
    label: "Short summary",
    role: "author",
    exampleText: "A short note about this entry",
  },
  {
    key: "owner",
    fieldType: "select",
    label: "Record owner",
    role: "editor",
    exampleText: "Choose a contributor",
  },
  {
    key: "date",
    fieldType: "calendar",
    label: "Visit date",
    role: "author",
    exampleText: "Pick a date",
  },
  {
    key: "score",
    fieldType: "integer",
    label: "Score",
    role: "reviewer",
    exampleText: "Between one and five",
  },
  {
    key: "tags",
    fieldType: "chips",
    label: "Keywords",
    role: "author",
    exampleText: "Add a topic",
  },
  {
    key: "access",
    fieldType: "select",
    label: "Visibility",
    role: "editor",
    exampleText: "Project members",
  },
  {
    key: "session",
    fieldType: "select",
    label: "Session type",
    role: "author",
    exampleText: "Reading practice",
  },
  {
    key: "token",
    fieldType: "text",
    label: "Text token",
    role: "author",
    exampleText: "Choose a word",
  },
  {
    key: "passwordLabel",
    fieldType: "text",
    label: "Password label",
    role: "editor",
    exampleText: "Change field wording",
  },
  {
    key: "help",
    fieldType: "multiline",
    label: "Help text",
    role: "editor",
    exampleText: "Add an instruction",
  },
  {
    key: "role",
    fieldType: "select",
    label: "Contributor role",
    role: "editor",
    exampleText: "Choose a role",
  },
];
export function fieldsForRole(role) {
  const hints = [];
  for (const field of fieldHints) {
    if (role === "editor" || role === field.role) {
      hints.push(field);
    }
  }
  return hints;
}
export function passwordLabelFor(role) {
  const hints = fieldsForRole(role);
  const found = hints.find(field => field.key === "passwordLabel");
  return found ? found.label : "";
}
export function clearFieldSelection(session) {
  return {
    ...session,
    fieldKey: null,
    fieldLabel: "",
  };
}
export function fieldSuggestion(key) {
  const field = fieldHints.find(candidate => candidate.key === key);
  if (field === undefined) {
    return "Choose a field";
  }
  return field.exampleText;
}
