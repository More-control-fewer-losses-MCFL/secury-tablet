import 'system_models.dart';

class AdminProfessor {
  AdminProfessor.fromJson(Map<String, dynamic> json)
    : professor = Professor.fromJson(json),
      maskedBadge = json['masked_badge'] as String,
      email = json['email'] as String?,
      username = json['username'] as String?,
      pendingTablets = json['pending_tablets'] as int? ?? 0,
      badgeRevision = json['badge_revision'] as String?;

  final Professor professor;
  final String maskedBadge;
  final String? email;
  final String? username;
  final int pendingTablets;
  final String? badgeRevision;
}

class ProfessorSearchPage {
  ProfessorSearchPage.fromJson(Map<String, dynamic> json)
    : items = (json['items'] as List)
          .cast<Map<String, dynamic>>()
          .map(AdminProfessor.fromJson)
          .toList(growable: false),
      hasMore = json['has_more'] as bool,
      matchedBadgeId = json['matched_badge_id'] as int?;

  final List<AdminProfessor> items;
  final bool hasMore;
  final int? matchedBadgeId;
}

class ProfessorCsvCounts {
  ProfessorCsvCounts.fromJson(Map<String, dynamic> json)
    : created = json['created'] as int,
      updated = json['updated'] as int,
      unchanged = json['unchanged'] as int;

  final int created;
  final int updated;
  final int unchanged;
}

class ProfessorCsvPreview {
  ProfessorCsvPreview.fromJson(Map<String, dynamic> json)
    : counts = ProfessorCsvCounts.fromJson(json),
      errors = json['errors'] as int,
      token = json['preview_token'] as String?,
      rows = (json['rows'] as List)
          .cast<Map<String, dynamic>>()
          .map(ProfessorCsvRow.fromJson)
          .toList(growable: false);

  final ProfessorCsvCounts counts;
  final int errors;
  final String? token;
  final List<ProfessorCsvRow> rows;
}

class ProfessorCsvValues {
  ProfessorCsvValues.fromJson(Map<String, dynamic> json)
    : name = json['name'] as String,
      registration = json['registration'] as String,
      maskedBadge = json['masked_badge'] as String,
      active = json['active'] as bool;

  final String name;
  final String registration;
  final String maskedBadge;
  final bool active;
}

class ProfessorCsvRow {
  ProfessorCsvRow.fromJson(Map<String, dynamic> json)
    : line = json['line'] as int,
      action = json['action'] as String,
      changedFields = (json['changed_fields'] as List).cast<String>(),
      pendingTablets = json['pending_tablets'] as int,
      requiresConfirmation = json['requires_confirmation'] as bool,
      before = _values(json['before']),
      after = _values(json['after']),
      message = json['message'] as String?;

  final int line;
  final String action;
  final List<String> changedFields;
  final int pendingTablets;
  final bool requiresConfirmation;
  final ProfessorCsvValues? before;
  final ProfessorCsvValues? after;
  final String? message;

  static ProfessorCsvValues? _values(Object? value) =>
      value is Map<String, dynamic> ? ProfessorCsvValues.fromJson(value) : null;
}
