package guide.transit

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
        key = "stop",
        title = "Stop name",
        section = "Route",
        description = "Identify the stop on the printed timetable",
        emptyText = "Unnamed stop",
        shortcut = "s",
    ),
    DisplayField(
        key = "platform",
        title = "Platform",
        section = "Station",
        description = "Show the place to wait for boarding",
        emptyText = "Check station board",
        shortcut = "p",
    ),
    DisplayField(
        key = "transfer",
        title = "Transfer note",
        section = "Station",
        description = "Describe how to reach the next service",
        emptyText = "Direct route",
        shortcut = "t",
    ),
    DisplayField(
        key = "color",
        title = "Line color",
        section = "Route",
        description = "Distinguish the line on a printed map",
        emptyText = "Neutral line",
        shortcut = "c",
    ),
    DisplayField(
        key = "direction",
        title = "Destination sign",
        section = "Route",
        description = "Read the destination on the front of the vehicle",
        emptyText = "Direction unknown",
        shortcut = "d",
    ),
    DisplayField(
        key = "shelter",
        title = "Waiting shelter",
        section = "Station",
        description = "Locate the covered waiting area",
        emptyText = "No shelter indicated",
        shortcut = "h",
    ),
    DisplayField(
        key = "lift",
        title = "Lift access",
        section = "Facilities",
        description = "Find a step free way to the platform",
        emptyText = "Ask at station",
        shortcut = "l",
    ),
    DisplayField(
        key = "board",
        title = "Notice board",
        section = "Facilities",
        description = "Show where service notices are posted",
        emptyText = "No board shown",
        shortcut = "b",
    ),
    DisplayField(
        key = "exit",
        title = "Exit label",
        section = "Station",
        description = "Identify the closest signed exit",
        emptyText = "Main exit",
        shortcut = "e",
    ),
    DisplayField(
        key = "seat",
        title = "Priority seating",
        section = "Facilities",
        description = "Locate the reserved seating area",
        emptyText = "See carriage signs",
        shortcut = "a",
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
