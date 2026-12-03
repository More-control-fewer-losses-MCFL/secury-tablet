import 'dart:convert';

import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:frontend_flutter/core/theme/app_theme.dart';
import 'package:frontend_flutter/features/schedule/schedule_page.dart';
import 'package:frontend_flutter/models/system_models.dart';
import 'package:frontend_flutter/services/app_controller.dart';
import 'package:frontend_flutter/services/system_api.dart';
import 'package:http/http.dart' as http;
import 'package:http/testing.dart';

const _slotRows = [
  ('T1', 'Turno 1 completo', '07:30–11:30 e 13:00–14:30', 3),
  ('T1A', 'Turno 1 · 1ª parte', '07:30–11:30', 3),
  ('T1B', 'Turno 1 · 2ª parte', '13:00–14:30', 4),
  ('T2', 'Turno 2 completo', '14:45–17:00 e 18:00–21:45', 5),
  ('T2A', 'Turno 2 · 1ª parte', '14:45–17:00', 5),
  ('T2B', 'Turno 2 · 2ª parte', '18:00–21:45', 0),
];

Map<String, Object?> _availability() => {
  'date': '2026-12-08',
  'capacity': 5,
  'parts': <Object?>[],
  'slots': [
    for (final (code, label, times, free) in _slotRows)
      {
        'code': code,
        'label': label,
        'times': times,
        'parts': <String>[],
        'free': free,
      },
  ],
};

Map<String, Object?> _booking({
  int id = 1,
  int quantity = 2,
  int original = 2,
  String? note,
  String status = 'SCHEDULED',
  String slot = 'T1',
}) => {
  'id': id,
  'date': '2026-12-08',
  'slot': slot,
  'slot_label': 'Turno 1 completo',
  'times': '07:30–11:30 e 13:00–14:30',
  'quantity': quantity,
  'original_quantity': original,
  'adjustment_note': note,
  'purpose': 'Aula de pesquisa',
  'class_name': '9A',
  'status': status,
  'professor_id': 7,
  'professor_name': 'Ana Teste',
  'registration': 'P-007',
  'created_by': 'professor',
  'created_at': '2026-12-07T10:00:00Z',
};

http.Response _json(Object? body, [int status = 200]) => http.Response(
  jsonEncode(body),
  status,
  headers: {'content-type': 'application/json'},
);

SystemApi _api(
  List<http.Request> requests, {
  List<Map<String, Object?>>? bookings,
  http.Response? createResponse,
  Map<String, Object?>? notices,
}) => SystemApi(
  baseUrl: 'http://test.local',
  httpClient: MockClient((request) async {
    requests.add(request);
    final path = request.url.path;
    if (path == '/schedule/calendar') {
      return _json({
        'month': request.url.queryParameters['month'],
        'capacity': 5,
        'days': [
          {
            'date': '2026-12-08',
            'capacity': 5,
            'bookings': 1,
            'reserved': {'P1': 2, 'P2': 2},
          },
          {
            'date': '2026-12-09',
            'capacity': 4,
            'bookings': 0,
            'reserved': <String, int>{},
          },
        ],
      });
    }
    if (path == '/schedule/availability') return _json(_availability());
    if (path == '/bookings' && request.method == 'GET') {
      return _json(bookings ?? <Object?>[]);
    }
    if (path == '/bookings' && request.method == 'POST') {
      return createResponse ?? _json(_booking(), 201);
    }
    if (path == '/bookings/1/cancel') {
      return _json(_booking(status: 'CANCELLED'));
    }
    if (path == '/notifications') {
      return _json(notices ?? {'unread': 0, 'items': <Object?>[]});
    }
    return _json({'detail': 'Rota não encontrada'}, 404);
  }),
);

AppController _teacher(SystemApi api) {
  final controller = AppController(api);
  controller.professor = Professor(
    id: 7,
    name: 'Ana Teste',
    registration: 'P-007',
    active: true,
    createdAt: DateTime(2026, 1, 1),
  );
  return controller;
}

AppController _admin(SystemApi api) {
  final controller = AppController(api);
  controller.adminSession = const AdminSession(
    username: 'admin',
    accessToken: 'token',
    expiresIn: 600,
  );
  return controller;
}

Future<void> _pumpPage(WidgetTester tester, AppController controller) async {
  tester.view.physicalSize = const Size(900, 3200);
  tester.view.devicePixelRatio = 1;
  addTearDown(tester.view.resetPhysicalSize);
  addTearDown(tester.view.resetDevicePixelRatio);
  await tester.pumpWidget(
    MaterialApp(
      theme: AppTheme.light,
      home: Scaffold(
        body: SingleChildScrollView(
          child: SchedulePage(
            controller: controller,
            today: DateTime(2026, 12, 7),
          ),
        ),
      ),
    ),
  );
  await tester.pumpAndSettle();
}

Future<void> _tap(WidgetTester tester, Key key) async {
  await tester.tap(find.byKey(key));
  await tester.pumpAndSettle();
}

Future<void> _fillForm(
  WidgetTester tester, {
  String quantity = '2',
  String purpose = 'Aula de pesquisa',
  String className = '9A',
}) async {
  await tester.enterText(find.byKey(const Key('booking-quantity')), quantity);
  await tester.enterText(find.byKey(const Key('booking-purpose')), purpose);
  await tester.enterText(find.byKey(const Key('booking-class')), className);
}

void main() {
  testWidgets('the calendar shows the month and the free tablets per day', (
    tester,
  ) async {
    final requests = <http.Request>[];
    await _pumpPage(tester, _teacher(_api(requests)));

    expect(find.text('dezembro de 2026'), findsOneWidget);
    expect(find.text('3 livres'), findsOneWidget);
    expect(find.text('4 livres'), findsOneWidget);
    final calendar = requests.firstWhere(
      (request) => request.url.path == '/schedule/calendar',
    );
    expect(calendar.url.queryParameters['month'], '2026-12');
  });

  testWidgets('past days cannot be selected', (tester) async {
    final requests = <http.Request>[];
    await _pumpPage(tester, _teacher(_api(requests)));

    await _tap(tester, const Key('day-3'));

    expect(
      requests.where((request) => request.url.path == '/schedule/availability'),
      isEmpty,
    );
    expect(find.text('Turno 1 completo'), findsNothing);
  });

  testWidgets('choosing a day lists the options and a full one is disabled', (
    tester,
  ) async {
    final requests = <http.Request>[];
    await _pumpPage(tester, _teacher(_api(requests)));

    await _tap(tester, const Key('day-8'));

    expect(find.text('terça-feira, 08/12/2026'), findsOneWidget);
    expect(find.text('Turno 1 completo'), findsOneWidget);
    expect(find.text('Turno 2 · 2ª parte'), findsOneWidget);
    expect(find.text('07:30–11:30 e 13:00–14:30 · 3 livres'), findsOneWidget);
    expect(find.text('18:00–21:45 · 0 livres'), findsOneWidget);
    expect(find.byKey(const Key('booking-submit')), findsNothing);

    await _tap(tester, const Key('slot-T2B'));
    expect(find.byKey(const Key('booking-submit')), findsNothing);

    await _tap(tester, const Key('slot-T1'));
    expect(find.byKey(const Key('booking-submit')), findsOneWidget);
    expect(find.text('Até 3 tablets neste horário.'), findsOneWidget);
  });

  testWidgets('the class is required before booking', (tester) async {
    final requests = <http.Request>[];
    await _pumpPage(tester, _teacher(_api(requests)));
    await _tap(tester, const Key('day-8'));
    await _tap(tester, const Key('slot-T1'));

    await _fillForm(tester, className: '');
    await _tap(tester, const Key('booking-submit'));

    expect(find.text('Informe a turma.'), findsOneWidget);
    expect(
      requests.where(
        (request) => request.url.path == '/bookings' && request.method == 'POST',
      ),
      isEmpty,
    );
  });

  testWidgets('asking for more than is free is rejected before sending', (
    tester,
  ) async {
    final requests = <http.Request>[];
    await _pumpPage(tester, _teacher(_api(requests)));
    await _tap(tester, const Key('day-8'));
    await _tap(tester, const Key('slot-T1'));

    await _fillForm(tester, quantity: '4');
    await _tap(tester, const Key('booking-submit'));

    expect(find.text('Só há 3 tablet(s) livre(s) nesse horário.'), findsOneWidget);
    expect(
      requests.where(
        (request) => request.url.path == '/bookings' && request.method == 'POST',
      ),
      isEmpty,
    );
  });

  testWidgets('books the chosen option and reloads the calendar', (
    tester,
  ) async {
    final requests = <http.Request>[];
    await _pumpPage(tester, _teacher(_api(requests)));
    await _tap(tester, const Key('day-8'));
    await _tap(tester, const Key('slot-T1'));

    await _fillForm(tester);
    await _tap(tester, const Key('booking-submit'));

    final posts = requests.where(
      (request) => request.url.path == '/bookings' && request.method == 'POST',
    );
    expect(posts, hasLength(1));
    expect(jsonDecode(posts.single.body), {
      'date': '2026-12-08',
      'slot': 'T1',
      'quantity': 2,
      'purpose': 'Aula de pesquisa',
      'class_name': '9A',
    });
    expect(
      find.text('Reserva feita: 2 tablets em 08/12/2026, Turno 1 completo.'),
      findsOneWidget,
    );
    expect(
      requests.where((request) => request.url.path == '/schedule/calendar'),
      hasLength(2),
    );
  });

  testWidgets('shows the server message when the option is no longer free', (
    tester,
  ) async {
    final requests = <http.Request>[];
    final api = _api(
      requests,
      createResponse: _json({
        'code': 'BookingUnavailableError',
        'detail': 'Só há 1 tablet(s) livre(s) nesse horário; você pediu 2.',
      }, 409),
    );
    await _pumpPage(tester, _teacher(api));
    await _tap(tester, const Key('day-8'));
    await _tap(tester, const Key('slot-T1'));

    await _fillForm(tester);
    await _tap(tester, const Key('booking-submit'));

    expect(
      find.text('Só há 1 tablet(s) livre(s) nesse horário; você pediu 2.'),
      findsOneWidget,
    );
  });

  testWidgets('a reduced booking explains what changed', (tester) async {
    final requests = <http.Request>[];
    final api = _api(
      requests,
      bookings: [
        _booking(
          quantity: 2,
          original: 3,
          note:
              'Reduzida de 3 para 2 em 07/12/2026: tablets reservados entraram em manutenção.',
        ),
        _booking(id: 2, quantity: 1, original: 1, status: 'CANCELLED'),
      ],
    );
    await _pumpPage(tester, _teacher(api));

    expect(find.text('Reserva ajustada'), findsOneWidget);
    expect(
      find.text(
        'Reduzida de 3 para 2 em 07/12/2026: tablets reservados entraram em manutenção.',
      ),
      findsOneWidget,
    );
    expect(find.text('Pedido original: 3 tablets.'), findsOneWidget);
    expect(find.text('Agendado'), findsOneWidget);
    expect(find.text('Cancelado'), findsOneWidget);
    expect(find.byKey(const Key('cancel-booking-1')), findsOneWidget);
    expect(find.byKey(const Key('cancel-booking-2')), findsNothing);
  });

  testWidgets('cancels a booking after confirming', (tester) async {
    final requests = <http.Request>[];
    final api = _api(requests, bookings: [_booking()]);
    await _pumpPage(tester, _teacher(api));

    await _tap(tester, const Key('cancel-booking-1'));
    expect(find.text('Cancelar reserva?'), findsOneWidget);
    await _tap(tester, const Key('confirm-cancel-booking'));

    expect(
      requests.where((request) => request.url.path == '/bookings/1/cancel'),
      hasLength(1),
    );
    expect(find.text('Reserva cancelada.'), findsOneWidget);
  });

  testWidgets('keeping the booking sends nothing', (tester) async {
    final requests = <http.Request>[];
    final api = _api(requests, bookings: [_booking()]);
    await _pumpPage(tester, _teacher(api));

    await _tap(tester, const Key('cancel-booking-1'));
    await tester.tap(find.text('Manter reserva'));
    await tester.pumpAndSettle();

    expect(
      requests.where((request) => request.url.path == '/bookings/1/cancel'),
      isEmpty,
    );
  });

  testWidgets('moving to another month reloads calendar and bookings', (
    tester,
  ) async {
    final requests = <http.Request>[];
    await _pumpPage(tester, _teacher(_api(requests)));

    await _tap(tester, const Key('month-next'));

    expect(find.text('janeiro de 2027'), findsOneWidget);
    final calendar = requests.lastWhere(
      (request) => request.url.path == '/schedule/calendar',
    );
    expect(calendar.url.queryParameters['month'], '2027-01');
    final list = requests.lastWhere(
      (request) => request.url.path == '/bookings' && request.method == 'GET',
    );
    expect(list.url.queryParameters['start'], '2027-01-01');
    expect(list.url.queryParameters['end'], '2027-01-31');
  });

  testWidgets('the administrator sees everyone but does not book', (
    tester,
  ) async {
    final requests = <http.Request>[];
    final api = _api(requests, bookings: [_booking()]);
    await _pumpPage(tester, _admin(api));

    expect(find.text('Agendamentos'), findsOneWidget);
    expect(find.text('Ana Teste (P-007)'), findsOneWidget);
    expect(find.byKey(const Key('cancel-booking-1')), findsOneWidget);

    await _tap(tester, const Key('day-8'));
    expect(find.text('Turno 1 completo'), findsWidgets);
    expect(find.byKey(const Key('booking-submit')), findsNothing);
    expect(find.byKey(const Key('booking-quantity')), findsNothing);
    expect(
      find.text('A reserva é feita pelo próprio professor, na área dele.'),
      findsOneWidget,
    );
    expect(
      requests.where((request) => request.url.path == '/notifications'),
      isEmpty,
    );
  });

  testWidgets('a professor sees the unread notices above the calendar', (
    tester,
  ) async {
    final requests = <http.Request>[];
    final api = _api(
      requests,
      notices: {
        'unread': 1,
        'items': [
          {
            'id': 4,
            'kind': 'BOOKING_REDUCED',
            'title': 'Reserva de 08/12/2026 reduzida',
            'message': 'Seu pedido foi reduzido de 3 para 2 tablets.',
            'booking_id': 1,
            'created_at': '2026-12-07T13:00:00Z',
            'read': false,
          },
        ],
      },
    );
    await _pumpPage(tester, _teacher(api));

    expect(find.byKey(const Key('notices-card')), findsOneWidget);
    expect(find.text('Reserva de 08/12/2026 reduzida'), findsOneWidget);
  });
}
