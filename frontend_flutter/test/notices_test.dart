import 'dart:convert';

import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:frontend_flutter/features/notices/notices_card.dart';
import 'package:frontend_flutter/services/system_api.dart';
import 'package:http/http.dart' as http;
import 'package:http/testing.dart';

Map<String, Object?> _notice(int id, {bool read = false}) => {
  'id': id,
  'kind': 'BOOKING_REDUCED',
  'title': 'Reserva $id reduzida',
  'message': 'Seu pedido foi reduzido por causa de uma manutenção.',
  'booking_id': id,
  'created_at': '2026-12-07T13:00:00Z',
  'read': read,
};

http.Response _json(Object? body, [int status = 200]) => http.Response(
  jsonEncode(body),
  status,
  headers: {'content-type': 'application/json'},
);

/// Servidor de mentira: guarda quais avisos ainda estão sem leitura.
SystemApi _api(List<http.Request> requests, List<int> unread, {int? failWith}) =>
    SystemApi(
      baseUrl: 'http://test.local',
      httpClient: MockClient((request) async {
        requests.add(request);
        if (failWith != null) return _json({'detail': 'x'}, failWith);
        final path = request.url.path;
        if (path == '/notifications') {
          return _json({
            'unread': unread.length,
            'items': [for (final id in unread) _notice(id)],
          });
        }
        if (path == '/notifications/read-all') {
          final marked = unread.length;
          unread.clear();
          return _json({'marked': marked});
        }
        final match = RegExp(r'^/notifications/(\d+)/read$').firstMatch(path);
        if (match != null) {
          unread.remove(int.parse(match.group(1)!));
          return _json(_notice(int.parse(match.group(1)!), read: true));
        }
        return _json({'detail': 'Rota não encontrada'}, 404);
      }),
    );

Future<void> _pump(WidgetTester tester, SystemApi api) async {
  await tester.pumpWidget(
    MaterialApp(
      home: Scaffold(
        body: SingleChildScrollView(child: NoticesCard(api: api)),
      ),
    ),
  );
  await tester.pumpAndSettle();
}

void main() {
  testWidgets('shows nothing when there are no unread notices', (tester) async {
    await _pump(tester, _api(<http.Request>[], <int>[]));

    expect(find.byKey(const Key('notices-card')), findsNothing);
  });

  testWidgets('shows nothing when the notices cannot be loaded', (tester) async {
    await _pump(tester, _api(<http.Request>[], <int>[1], failWith: 500));

    expect(find.byKey(const Key('notices-card')), findsNothing);
    expect(tester.takeException(), isNull);
  });

  testWidgets('lists the unread notices and asks only for unread ones', (
    tester,
  ) async {
    final requests = <http.Request>[];
    await _pump(tester, _api(requests, [1, 2]));

    expect(find.text('2 avisos novos'), findsOneWidget);
    expect(find.text('Reserva 1 reduzida'), findsOneWidget);
    expect(find.text('Reserva 2 reduzida'), findsOneWidget);
    expect(requests.first.url.queryParameters['unread_only'], 'true');
  });

  testWidgets('marking one notice as read removes it from the card', (
    tester,
  ) async {
    final requests = <http.Request>[];
    await _pump(tester, _api(requests, [1, 2]));

    await tester.tap(find.byKey(const Key('notice-read-1')));
    await tester.pumpAndSettle();

    expect(
      requests.where((request) => request.url.path == '/notifications/1/read'),
      hasLength(1),
    );
    expect(find.text('Reserva 1 reduzida'), findsNothing);
    expect(find.text('1 aviso novo'), findsOneWidget);
  });

  testWidgets('marking all as read hides the card', (tester) async {
    final requests = <http.Request>[];
    await _pump(tester, _api(requests, [1, 2, 3]));

    await tester.tap(find.byKey(const Key('notices-read-all')));
    await tester.pumpAndSettle();

    expect(
      requests.where((request) => request.url.path == '/notifications/read-all'),
      hasLength(1),
    );
    expect(find.byKey(const Key('notices-card')), findsNothing);
  });
}
