export const proofMarks = [
  {
    key: "insert",
    label: "Insert text",
    category: "copy",
    role: "editor",
    placement: "After word",
  },
  {
    key: "remove",
    label: "Delete text",
    category: "copy",
    role: "editor",
    placement: "Across word",
  },
  {
    key: "swap",
    label: "Transpose",
    category: "copy",
    role: "editor",
    placement: "Between words",
  },
  {
    key: "space",
    label: "Add space",
    category: "spacing",
    role: "editor",
    placement: "At boundary",
  },
  {
    key: "join",
    label: "Join words",
    category: "spacing",
    role: "editor",
    placement: "At space",
  },
  {
    key: "line",
    label: "New line",
    category: "layout",
    role: "designer",
    placement: "At break",
  },
  {
    key: "indent",
    label: "Indent",
    category: "layout",
    role: "designer",
    placement: "At margin",
  },
  {
    key: "align",
    label: "Align",
    category: "layout",
    role: "designer",
    placement: "At margin",
  },
  {
    key: "caption",
    label: "Check caption",
    category: "review",
    role: "reader",
    placement: "Under image",
  },
  {
    key: "page",
    label: "Check page",
    category: "review",
    role: "reader",
    placement: "Near number",
  },
  {
    key: "name",
    label: "Check spelling",
    category: "review",
    role: "reader",
    placement: "After name",
  },
  {
    key: "done",
    label: "Resolved",
    category: "review",
    role: "editor",
    placement: "Next to mark",
  },
];
export function marksInCategory(category) {
  return proofMarks.filter(mark => mark.category === category);
}
export function proofRoleLabels(role) {
  return proofMarks
    .filter(mark => mark.role === role)
    .map(mark => mark.label);
}
export function makeMark(key, position) {
  const mark = proofMarks.find(row => row.key === key);
  if (!mark) {
    return null;
  }
  return {
    key: mark.key,
    label: mark.label,
    position,
    category: mark.category,
  };
}
export function orderedMarks(session) {
  return session.marks.slice().sort((left, right) => {
    const delta = left.position - right.position;
    return delta || left.key.localeCompare(right.key);
  });
}
