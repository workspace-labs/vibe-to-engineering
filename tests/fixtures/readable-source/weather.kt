package guide.weather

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
        key = "sky",
        title = "Sky state",
        section = "Observation",
        description = "Describe the sky above the station",
        emptyText = "Sky unobserved",
        shortcut = "s",
    ),
    DisplayField(
        key = "wind",
        title = "Wind direction",
        section = "Observation",
        description = "Describe where the wind comes from",
        emptyText = "Calm air",
        shortcut = "w",
    ),
    DisplayField(
        key = "screen",
        title = "Instrument screen",
        section = "Station",
        description = "Locate the screen used for readings",
        emptyText = "Screen unspecified",
        shortcut = "c",
    ),
    DisplayField(
        key = "rain",
        title = "Rain gauge",
        section = "Instrument",
        description = "Identify the gauge at this site",
        emptyText = "Gauge unlisted",
        shortcut = "r",
    ),
    DisplayField(
        key = "cloud",
        title = "Cloud form",
        section = "Observation",
        description = "Choose the cloud shape seen overhead",
        emptyText = "No cloud reported",
        shortcut = "l",
    ),
    DisplayField(
        key = "site",
        title = "Station name",
        section = "Station",
        description = "Show which site supplied the reading",
        emptyText = "Unknown station",
        shortcut = "a",
    ),
    DisplayField(
        key = "vane",
        title = "Wind vane",
        section = "Instrument",
        description = "Mark the vane used for direction",
        emptyText = "No vane recorded",
        shortcut = "v",
    ),
    DisplayField(
        key = "sight",
        title = "Visibility note",
        section = "Observation",
        description = "Describe the farthest visible landmark",
        emptyText = "Visibility unknown",
        shortcut = "h",
    ),
    DisplayField(
        key = "ground",
        title = "Ground cover",
        section = "Station",
        description = "Describe the surface near the instrument",
        emptyText = "Surface unspecified",
        shortcut = "g",
    ),
    DisplayField(
        key = "chart",
        title = "Recording chart",
        section = "Instrument",
        description = "Link the paper chart to this reading",
        emptyText = "No chart filed",
        shortcut = "t",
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
