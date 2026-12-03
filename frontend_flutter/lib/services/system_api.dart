import 'package:http/http.dart' as http;

import '../core/network/api_client.dart';
import '../core/utils/display.dart';
import '../models/admin_monitoring.dart';
import '../models/professor_admin.dart';
import '../models/schedule_models.dart';
import '../models/system_models.dart';

class SystemApi {
  SystemApi({
    required String baseUrl,
    ApiClient? client,
    http.Client? httpClient,
  }) : _client = client ?? ApiClient(baseUrl: baseUrl, client: httpClient);

  final ApiClient _client;

  Future<AdminSession> loginAdmin(String username, String password) async {
    final session = AdminSession.fromJson(
      _asMap(
        await _client.post('/admin/login', {
          'username': username,
          'password': password,
        }),
      ),
    );
    _client.accessToken = session.accessToken;
    try {
      final verified = _asMap(await _client.get('/admin/session'));
      if (verified['username'] != session.username ||
          verified['role'] != 'admin') {
        throw const FormatException(
          'A API não confirmou a sessão administrativa.',
        );
      }
      return session;
    } catch (_) {
      _client.accessToken = null;
      rethrow;
    }
  }

  void clearAdminSession() => _client.accessToken = null;

  Future<void> authorizeTerminal() async {
    await _client.post('/terminal/authorize', {});
  }

  Future<({Professor professor, int expiresIn})> loginTeacher(
    String uid,
  ) async {
    final result = _asMap(
      await _client.post('/auth/rfid', {'badge_uid': uid.trim()}),
    );
    final token = result['access_token'] as String;
    final professor = Professor.fromJson(_asMap(result['professor']));
    final expiresIn = result['expires_in'] as int;
    _client.accessToken = token;
    return (professor: professor, expiresIn: expiresIn);
  }

  Future<({Professor professor, int expiresIn})> loginProfessor(
    String username,
    String password,
  ) async {
    final result = _asMap(
      await _client.post('/auth/professor/login', {
        'username': username.trim(),
        'password': password,
      }),
    );
    final professor = Professor.fromJson(_asMap(result['professor']));
    _client.accessToken = result['access_token'] as String;
    try {
      final session = _asMap(await _client.get('/auth/professor/session'));
      final verified = Professor.fromJson(_asMap(session['professor']));
      if (session['role'] != 'professor' || verified.id != professor.id) {
        throw const FormatException(
          'A API não confirmou a sessão de professor.',
        );
      }
      return (professor: verified, expiresIn: result['expires_in'] as int);
    } catch (_) {
      _client.accessToken = null;
      rethrow;
    }
  }

  Future<String> setProfessorCredentials({
    required int professorId,
    required String username,
    required String password,
  }) async {
    final result = _asMap(
      await _client.post('/admin/professors/$professorId/credentials', {
        'username': username.trim(),
        'password': password,
      }),
    );
    return result['username'] as String;
  }

  Future<({int created, int updated, int unchanged})> syncProfessors() async {
    final value = _asMap(
      await _client.post('/admin/professors/sync-google-sheets', {}),
    );
    return (
      created: value['created'] as int,
      updated: value['updated'] as int,
      unchanged: value['unchanged'] as int,
    );
  }

  Future<Professor> lookupProfessor(String uid) async => Professor.fromJson(
    _asMap(
      await _client.post('/admin/professors/lookup', {'badge_uid': uid.trim()}),
    ),
  );

  Future<ProfessorSearchPage> searchProfessors({
    required String query,
    bool? active,
    int offset = 0,
  }) async => ProfessorSearchPage.fromJson(
    _asMap(
      await _client.post('/admin/professors/search', {
        'query': query,
        'active': active,
        'offset': offset,
      }),
    ),
  );

  Future<AdminProfessor> professorDetail(int id) async =>
      AdminProfessor.fromJson(
        _asMap(await _client.get('/admin/professors/$id')),
      );

  Future<AdminProfessor> editProfessorProfile({
    required int id,
    required String name,
    required String registration,
    String? email,
  }) async => AdminProfessor.fromJson(
    _asMap(
      await _client.post('/admin/professors/$id/details', {
        'name': name,
        'registration': registration,
        'email': ?email,
      }),
    ),
  );

  /// Exclui o cadastro (irreversível). A matrícula digitada confirma o alvo.
  Future<void> deleteProfessor({
    required int id,
    required String registration,
  }) async {
    await _client.post('/admin/professors/$id/delete', {
      'registration': registration,
    });
  }

  Future<AdminProfessor> replaceProfessorBadge({
    required int id,
    required String badge,
    required String revision,
  }) async => AdminProfessor.fromJson(
    _asMap(
      await _client.post('/admin/professors/$id/badge', {
        'badge_uid': badge,
        'badge_revision': revision,
      }),
    ),
  );

  Future<AdminProfessor> setProfessorActive(AdminProfessor record) async =>
      AdminProfessor.fromJson(
        _asMap(
          await _client.post(
            '/admin/professors/${record.professor.id}/active',
            {
              'active': !record.professor.active,
              'expected_active': record.professor.active,
              'expected_pending_tablets': record.pendingTablets,
            },
          ),
        ),
      );

  Future<ProfessorCsvPreview> previewProfessorCsv(String csv) async =>
      ProfessorCsvPreview.fromJson(
        _asMap(
          await _client.post('/admin/professors/csv/preview', {
            'csv_text': csv,
          }),
        ),
      );

  Future<ProfessorCsvCounts> applyProfessorCsv({
    required String csv,
    required String token,
    required bool confirmSensitive,
  }) async => ProfessorCsvCounts.fromJson(
    _asMap(
      await _client.post('/admin/professors/csv/apply', {
        'csv_text': csv,
        'preview_token': token,
        'confirm_sensitive': confirmSensitive,
      }),
    ),
  );

  Future<Professor> saveProfessor({
    int? id,
    required String name,
    required String registration,
    required String? badgeUid,
    required bool active,
    String? email,
  }) async => Professor.fromJson(
    _asMap(
      await _client.post(id == null ? '/admin/professors' : '/admin/professors/$id', {
        'name': name,
        'registration': registration,
        'email': ?email,
        'badge_uid': ?badgeUid,
        'active': active,
      }),
    ),
  );

  Future<ApiHealth> health() async =>
      ApiHealth.fromJson(_asMap(await _client.get('/health')));

  Future<AdminOverview> adminOverview() async =>
      AdminOverview.fromJson(_asMap(await _client.get('/admin/overview')));

  Future<List<RfidReading>> adminRfidReadings() async {
    final result = _asMap(await _client.get('/admin/rfid/leituras'));
    return (result['leituras'] as List)
        .map((row) => RfidReading.fromJson(_asMap(row)))
        .toList(growable: false);
  }

  Future<String> latestSheetBadgeUid() async {
    final result = _asMap(
      await _client.get('/admin/rfid/ultima-leitura-planilha'),
    );
    if (result['uid'] case final String uid when uid.isNotEmpty) return uid;
    throw const FormatException('Leitura RFID sem UID.');
  }

  Future<({int imported, int duplicate, int rejected})> importRfidReadings() async {
    final result = _asMap(await _client.post('/admin/rfid/importar', {}));
    return (
      imported: result['imported'] as int,
      duplicate: result['duplicate'] as int,
      rejected: result['rejected'] as int,
    );
  }

  Future<({int created, int updated, int unchanged})> importTablets() async {
    final result = _asMap(await _client.post('/admin/tablets/importar', {}));
    return (
      created: result['created'] as int,
      updated: result['updated'] as int,
      unchanged: result['unchanged'] as int,
    );
  }

  Future<List<AlertRecord>> adminAlerts({int limit = 30}) async {
    final value = await _client.get(
      '/admin/alerts',
      query: {'limit': '$limit'},
    );
    if (value is! List) {
      throw const FormatException(
        'Formato de alertas inválido recebido da API.',
      );
    }
    return value
        .map((item) => AlertRecord.fromJson(_asMap(item)))
        .toList(growable: false);
  }

  Future<Professor> identifyBadge(String uid) async {
    final encodedUid = Uri.encodeComponent(uid.trim());
    return Professor.fromJson(
      _asMap(await _client.get('/professors/by-badge/$encodedUid')),
    );
  }

  Future<List<Tablet>> tablets({String? status}) async {
    final query = status == null ? null : {'status': status};
    final value = await _client.get('/tablets', query: query);
    if (value is! List) {
      throw const FormatException(
        'Formato de tablets inválido recebido da API.',
      );
    }
    return value
        .map((item) => Tablet.fromJson(_asMap(item)))
        .toList(growable: false);
  }

  /// Admin: tira o tablet de circulação (motivo, dia da saída e devolução
  /// prevista; os três são obrigatórios).
  Future<Tablet> startMaintenance(
    int tabletId, {
    required String reason,
    required DateTime startsOn,
    required DateTime returnOn,
  }) async => Tablet.fromJson(
    _asMap(
      await _client.post('/tablets/$tabletId/maintenance', {
        'reason': reason,
        'starts_on': isoDate(startsOn),
        'return_on': isoDate(returnOn),
      }),
    ),
  );

  /// Admin: encerra a manutenção e devolve o tablet ao estoque.
  Future<Tablet> endMaintenance(int tabletId) async => Tablet.fromJson(
    _asMap(await _client.post('/tablets/$tabletId/maintenance/end', {})),
  );

  Future<Availability> availability() async =>
      Availability.fromJson(_asMap(await _client.get('/tablets/available')));

  Future<HistoryResultPage> history({
    int? professorId,
    String? status,
    DateTime? since,
    DateTime? until,
    int limit = 20,
    int offset = 0,
  }) async {
    final query = <String, String>{
      'limit': '$limit',
      'offset': '$offset',
      if (professorId != null) 'professor_id': '$professorId',
      if (status != null && status.isNotEmpty) 'status': status,
      if (since != null) 'since': since.toUtc().toIso8601String(),
      if (until != null) 'until': until.toUtc().toIso8601String(),
    };
    return HistoryResultPage.fromJson(
      _asMap(await _client.get('/history', query: query)),
    );
  }

  Future<CheckoutResult> createCheckout({
    String? badgeUid,
    required int quantity,
    required String purpose,
    String? className,
  }) async => CheckoutResult.fromJson(
    _asMap(
      await _client.post('/checkout-requests', {
        'badge_uid': ?badgeUid,
        'quantity': quantity,
        'purpose': purpose,
        if (className != null && className.isNotEmpty) 'class_name': className,
      }),
    ),
  );

  /// Quantos tablets estão livres em cada parte e opção do dia.
  Future<DayAvailability> dayAvailability(DateTime day) async =>
      DayAvailability.fromJson(
        _asMap(
          await _client.get(
            '/schedule/availability',
            query: {'date': isoDate(day)},
          ),
        ),
      );

  /// Resumo do mês: capacidade e reservas por dia.
  Future<MonthCalendar> monthCalendar(int year, int month) async {
    final text = '$year-${month.toString().padLeft(2, '0')}';
    return MonthCalendar.fromJson(
      _asMap(await _client.get('/schedule/calendar', query: {'month': text})),
    );
  }

  /// Professor vê só as suas reservas; o admin vê todas.
  Future<List<Booking>> bookings({
    required DateTime start,
    required DateTime end,
    bool includeCancelled = false,
  }) async {
    final value = await _client.get(
      '/bookings',
      query: {
        'start': isoDate(start),
        'end': isoDate(end),
        if (includeCancelled) 'include_cancelled': 'true',
      },
    );
    if (value is! List) {
      throw const FormatException('Formato de reservas inválido.');
    }
    return value
        .map((item) => Booking.fromJson(_asMap(item)))
        .toList(growable: false);
  }

  Future<Booking> createBooking({
    required DateTime day,
    required String slot,
    required int quantity,
    required String purpose,
    required String className,
  }) async => Booking.fromJson(
    _asMap(
      await _client.post('/bookings', {
        'date': isoDate(day),
        'slot': slot,
        'quantity': quantity,
        'purpose': purpose,
        'class_name': className,
      }),
    ),
  );

  Future<Booking> cancelBooking(int bookingId) async => Booking.fromJson(
    _asMap(await _client.post('/bookings/$bookingId/cancel', {})),
  );

  /// Avisos do professor (por exemplo, reserva reduzida por manutenção).
  Future<NoticeList> notices({bool unreadOnly = false}) async =>
      NoticeList.fromJson(
        _asMap(
          await _client.get(
            '/notifications',
            query: unreadOnly ? {'unread_only': 'true'} : null,
          ),
        ),
      );

  Future<void> markNoticeRead(int noticeId) async {
    await _client.post('/notifications/$noticeId/read', {});
  }

  Future<void> markAllNoticesRead() async {
    await _client.post('/notifications/read-all', {});
  }

  /// Demonstração sem leitor: confirma a retirada dos tablets pedidos.
  Future<CheckoutResult> confirmWithdrawalSimulated(int sessionId) async =>
      CheckoutResult.fromJson(
        _asMap(
          await _client.post('/checkout-requests/$sessionId/confirm-simulated', {}),
        ),
      );

  Future<CheckoutResult> reconcileReturn({
    required int sessionId,
    required String eventId,
  }) async => CheckoutResult.fromJson(
    _asMap(
      await _client.post('/returns/reconcile', {
        'session_id': sessionId,
        'event_id': eventId,
      }),
    ),
  );

  Map<String, dynamic> _asMap(Object? value) {
    if (value is Map<String, dynamic>) return value;
    throw const FormatException('Formato inesperado recebido da API.');
  }
}
