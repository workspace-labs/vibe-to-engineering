export const palette = [
  {
    key: "paper",
    label: "Paper",
    tokenType: "surface",
    theme: "light",
    usage: "Document background",
  },
  {
    key: "ink",
    label: "Ink",
    tokenType: "text",
    theme: "light",
    usage: "Main reading text",
  },
  {
    key: "slate",
    label: "Slate",
    tokenType: "text",
    theme: "light",
    usage: "Secondary reading text",
  },
  {
    key: "rule",
    label: "Rule",
    tokenType: "stroke",
    theme: "light",
    usage: "Form separator",
  },
  {
    key: "night",
    label: "Night",
    tokenType: "surface",
    theme: "dark",
    usage: "Window background",
  },
  {
    key: "snow",
    label: "Snow",
    tokenType: "text",
    theme: "dark",
    usage: "Main reading text",
  },
  {
    key: "mist",
    label: "Mist",
    tokenType: "text",
    theme: "dark",
    usage: "Supporting reading text",
  },
  {
    key: "edge",
    label: "Edge",
    tokenType: "stroke",
    theme: "dark",
    usage: "Window border",
  },
  {
    key: "focus",
    label: "Focus",
    tokenType: "outline",
    theme: "both",
    usage: "Keyboard selection",
  },
  {
    key: "muted",
    label: "Muted",
    tokenType: "tone",
    theme: "both",
    usage: "Archived selection",
  },
  {
    key: "notice",
    label: "Notice",
    tokenType: "tone",
    theme: "both",
    usage: "Editorial note",
  },
  {
    key: "accent",
    label: "Accent",
    tokenType: "tone",
    theme: "both",
    usage: "Selected chapter",
  },
];
export function availableTokens(theme) {
  const active = palette.filter(token => token.theme === theme || token.theme === "both");
  return active.map(token => ({
    key: token.key,
    name: token.label,
    group: token.tokenType,
    usage: token.usage,
  }));
}

export function findThemeToken(key, selectedTheme) {
  const options = availableTokens(selectedTheme);
  return options.find(option => option.key === key) ?? null;
}

export function previewLabel(token, width) {
  if (token === null) {
    return "Choose a colour";
  }
  const text = token.name + " / " + token.usage;
  return width < text.length ? token.name : text;
}

export function groupsForTheme(theme) {
  const groups = new Set();
  for (const token of availableTokens(theme)) {
    groups.add(token.group);
  }
  return Array.from(groups).sort();
}
