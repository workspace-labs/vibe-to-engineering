package guide.typography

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
        key = "face",
        title = "Typeface name",
        section = "Lettering",
        description = "Identify the family on the specimen",
        emptyText = "No face selected",
        shortcut = "f",
    ),
    DisplayField(
        key = "weight",
        title = "Stroke weight",
        section = "Lettering",
        description = "Describe the stroke thickness",
        emptyText = "Regular weight",
        shortcut = "w",
    ),
    DisplayField(
        key = "leading",
        title = "Line spacing",
        section = "Spacing",
        description = "Choose the space between baselines",
        emptyText = "Default leading",
        shortcut = "l",
    ),
    DisplayField(
        key = "tracking",
        title = "Letter spacing",
        section = "Spacing",
        description = "Show how far letters sit apart",
        emptyText = "Default tracking",
        shortcut = "t",
    ),
    DisplayField(
        key = "sample",
        title = "Sample text",
        section = "Specimen",
        description = "Choose a sentence for the proof",
        emptyText = "Enter a sentence",
        shortcut = "s",
    ),
    DisplayField(
        key = "measure",
        title = "Line measure",
        section = "Spacing",
        description = "Describe the width of the text column",
        emptyText = "Full column",
        shortcut = "m",
    ),
    DisplayField(
        key = "slant",
        title = "Letter slant",
        section = "Lettering",
        description = "Choose upright or slanted letters",
        emptyText = "Upright letters",
        shortcut = "i",
    ),
    DisplayField(
        key = "figure",
        title = "Figure style",
        section = "Specimen",
        description = "Show the number forms in the family",
        emptyText = "Default figures",
        shortcut = "g",
    ),
    DisplayField(
        key = "paper",
        title = "Specimen paper",
        section = "Specimen",
        description = "Choose stock for the printed proof",
        emptyText = "White paper",
        shortcut = "p",
    ),
    DisplayField(
        key = "caps",
        title = "Capital style",
        section = "Lettering",
        description = "Select capital forms for the heading",
        emptyText = "Standard capitals",
        shortcut = "c",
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
