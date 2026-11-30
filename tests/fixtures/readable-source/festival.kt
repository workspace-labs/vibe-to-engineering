package guide.festival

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
        key = "stage",
        title = "Stage name",
        section = "Venue",
        description = "Find the performance area on the site map",
        emptyText = "Main stage",
        shortcut = "s",
    ),
    DisplayField(
        key = "act",
        title = "Act title",
        section = "Program",
        description = "Show which act appears at this time",
        emptyText = "Title pending",
        shortcut = "a",
    ),
    DisplayField(
        key = "entry",
        title = "Entry gate",
        section = "Venue",
        description = "Locate the gate for arriving visitors",
        emptyText = "Main entrance",
        shortcut = "e",
    ),
    DisplayField(
        key = "host",
        title = "Stage host",
        section = "People",
        description = "Identify who introduces the next act",
        emptyText = "Host pending",
        shortcut = "h",
    ),
    DisplayField(
        key = "break",
        title = "Interval note",
        section = "Program",
        description = "Describe what happens between acts",
        emptyText = "Short interval",
        shortcut = "b",
    ),
    DisplayField(
        key = "sound",
        title = "Sound desk",
        section = "Venue",
        description = "Find the sound operator near the stage",
        emptyText = "Desk unmarked",
        shortcut = "d",
    ),
    DisplayField(
        key = "guest",
        title = "Guest artist",
        section = "People",
        description = "Credit the visiting performer",
        emptyText = "No guest announced",
        shortcut = "g",
    ),
    DisplayField(
        key = "print",
        title = "Program sheet",
        section = "Program",
        description = "Identify the sheet given to visitors",
        emptyText = "Digital program",
        shortcut = "p",
    ),
    DisplayField(
        key = "help",
        title = "Information desk",
        section = "People",
        description = "Find someone who can answer a question",
        emptyText = "Ask the host",
        shortcut = "i",
    ),
    DisplayField(
        key = "finish",
        title = "Closing note",
        section = "Program",
        description = "Describe the end of the performance",
        emptyText = "End of program",
        shortcut = "f",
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
