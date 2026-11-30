package guide.archive

private data class DisplayField(
    val key: String,
    val title: String,
    val section: String,
    val description: String,
    val emptyText: String,
    val shortcut: String,
)

private val fields = listOf(
    DisplayField(
        key = "box",
        title = "Box number",
        section = "Storage",
        description = "Identify the box within the collection",
        emptyText = "Unboxed",
        shortcut = "b",
    ),
    DisplayField(
        key = "series",
        title = "Series title",
        section = "Description",
        description = "Group records by their source",
        emptyText = "Untitled series",
        shortcut = "s",
    ),
    DisplayField(
        key = "folder",
        title = "Folder caption",
        section = "Storage",
        description = "Read the caption on the enclosing folder",
        emptyText = "Blank folder",
        shortcut = "f",
    ),
    DisplayField(
        key = "extent",
        title = "Physical extent",
        section = "Description",
        description = "Describe how much material is present",
        emptyText = "Extent unknown",
        shortcut = "e",
    ),
    DisplayField(
        key = "language",
        title = "Record language",
        section = "Description",
        description = "Identify the language of the documents",
        emptyText = "Language unknown",
        shortcut = "l",
    ),
    DisplayField(
        key = "shelf",
        title = "Shelf mark",
        section = "Storage",
        description = "Find the stored collection box",
        emptyText = "No shelf assigned",
        shortcut = "h",
    ),
    DisplayField(
        key = "condition",
        title = "Condition note",
        section = "Care",
        description = "Describe the visible state of the paper",
        emptyText = "Unexamined",
        shortcut = "c",
    ),
    DisplayField(
        key = "sleeve",
        title = "Protective sleeve",
        section = "Care",
        description = "Choose a sleeve for a loose item",
        emptyText = "No sleeve needed",
        shortcut = "v",
    ),
    DisplayField(
        key = "creator",
        title = "Record creator",
        section = "Description",
        description = "Identify the source of the collection",
        emptyText = "Creator unknown",
        shortcut = "r",
    ),
    DisplayField(
        key = "wrap",
        title = "Handling note",
        section = "Care",
        description = "Show how to support the item when opened",
        emptyText = "Use a flat surface",
        shortcut = "w",
    ),
)

fun sectionFor(key: String): String? {
    val item = fields.firstOrNull { it.key == key }
    return item?.section
}

fun captionFor(role: String, key: String, fallback: String): String {
    val item = fields.firstOrNull { it.key == key } ?: return fallback
    if (role == "reader") {
        return item.title
    }
    return item.description
}

fun selectedLabels(session: Set<String>): List<String> {
    return fields
        .filter { item -> session.contains(item.key) }
        .map { item -> item.title }
}

fun hintForToken(token: String): String? {
    val item = fields.firstOrNull { it.shortcut == token }
    return item?.emptyText
}

fun passwordCaption(labels: Map<String, String>): String {
    return labels["passwordLabel"] ?: "Password"
}
