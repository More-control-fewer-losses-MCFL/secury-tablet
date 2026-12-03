import 'dart:convert';

import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:frontend_flutter/features/tablets/tablet_maintenance_dialog.dart';
import 'package:frontend_flutter/models/system_models.dart';
import 'package:frontend_flutter/services/system_api.dart';
import 'package:http/http.dart' as http;
import 'package:http/testing.dart';

Tablet _tablet(String status, {String? reason}) => Tablet(
  id: 1,
  assetCode: 'TAB-001',
  hasRfidTag: true,
  status: status,
  updatedAt: DateTime(2026, 12, 3, 10),
  maintenanceReason: reason,
  maintenanceStartsOn: reason == null ? null : DateTime(2026, 12, 3),
  maintenanceReturnOn: reason == null ? null : DateTime(2026, 12, 10),
);

SystemApi _api(
  List<http.Request> requests,
  String status, {
  int adjusted = 0,
  int cancelled = 0,
}) => SystemApi(
  baseUrl: 'http://test.local',
  httpClient: MockClient((request) async {
    requests.add(request);
    return http.Response(
      jsonEncode({
        'id': 1,
        'asset_code': 'TAB-001',
        'has_rfid_tag': true,
        'status': status,
        'updated_at': '2026-12-03T10:00:00Z',
        'maintenance_reason': status == 'MAINTENANCE' ? 'Tela trincada' : null,
        'maintenance_starts_on': status == 'MAINTENANCE' ? '2026-12-03' : null,
        'maintenance_return_on': status == 'MAINTENANCE' ? '2026-12-10' : null,
        'adjusted_bookings': adjusted,
        'cancelled_bookings': cancelled,
      }),
      200,
      headers: {'content-type': 'application/json'},
    );
  }),
);

Future<List<bool?>> _open(
  WidgetTester tester,
  SystemApi api,
  Tablet tablet,
) async {
  final results = <bool?>[];
  await tester.pumpWidget(
    MaterialApp(
      home: Builder(
        builder: (context) => Scaffold(
          body: Center(
            child: ElevatedButton(
              onPressed: () async => results.add(
                await showTabletMaintenanceDialog(
                  context,
                  api: api,
                  tablet: tablet,
                ),
              ),
              child: const Text('abrir'),
            ),
          ),
        ),
      ),
    ),
  );
  await tester.tap(find.text('abrir'));
  await tester.pumpAndSettle();
  return results;
}

Future<void> _fill(
  WidgetTester tester, {
  String? reason,
  String? startsOn,
  String? returnOn,
}) async {
  if (reason != null) {
    await tester.enterText(find.byKey(const Key('maintenance-reason')), reason);
  }
  if (startsOn != null) {
    await tester.enterText(
      find.byKey(const Key('maintenance-starts-on')),
      startsOn,
    );
  }
  if (returnOn != null) {
    await tester.enterText(
      find.byKey(const Key('maintenance-return-on')),
      returnOn,
    );
  }
}

void main() {
  testWidgets('reason is required before sending a tablet to maintenance', (
    tester,
  ) async {
    final requests = <http.Request>[];
    await _open(tester, _api(requests, 'MAINTENANCE'), _tablet('AVAILABLE'));

    await _fill(tester, returnOn: '10/12/2026');
    await tester.tap(find.byKey(const Key('maintenance-start')));
    await tester.pumpAndSettle();

    expect(find.text('Informe o motivo da manutenção.'), findsOneWidget);
    expect(requests, isEmpty);
  });

  testWidgets('the expected return date cannot be left blank', (tester) async {
    final requests = <http.Request>[];
    await _open(tester, _api(requests, 'MAINTENANCE'), _tablet('AVAILABLE'));

    await _fill(tester, reason: 'Tela trincada');
    await tester.tap(find.byKey(const Key('maintenance-start')));
    await tester.pumpAndSettle();

    expect(find.text('Informe a devolução prevista.'), findsOneWidget);
    expect(requests, isEmpty);
  });

  testWidgets('the start date cannot be left blank', (tester) async {
    final requests = <http.Request>[];
    await _open(tester, _api(requests, 'MAINTENANCE'), _tablet('AVAILABLE'));

    await _fill(
      tester,
      reason: 'Tela trincada',
      startsOn: '',
      returnOn: '10/12/2026',
    );
    await tester.tap(find.byKey(const Key('maintenance-start')));
    await tester.pumpAndSettle();

    expect(find.text('Informe a data de saída.'), findsOneWidget);
    expect(requests, isEmpty);
  });

  testWidgets('an invalid or inverted date is rejected before sending', (
    tester,
  ) async {
    final requests = <http.Request>[];
    await _open(tester, _api(requests, 'MAINTENANCE'), _tablet('AVAILABLE'));

    await _fill(
      tester,
      reason: 'Tela trincada',
      startsOn: '05/12/2026',
      returnOn: '31/02/2026',
    );
    await tester.tap(find.byKey(const Key('maintenance-start')));
    await tester.pumpAndSettle();
    expect(find.text('Data inválida. Use dd/mm/aaaa.'), findsOneWidget);

    await _fill(tester, returnOn: '01/12/2026');
    await tester.tap(find.byKey(const Key('maintenance-start')));
    await tester.pumpAndSettle();
    expect(
      find.text('A devolução prevista não pode ser antes da saída.'),
      findsOneWidget,
    );
    expect(requests, isEmpty);
  });

  testWidgets('starts maintenance with reason and dates and closes the dialog', (
    tester,
  ) async {
    final requests = <http.Request>[];
    final results = await _open(
      tester,
      _api(requests, 'MAINTENANCE'),
      _tablet('AVAILABLE'),
    );

    await _fill(
      tester,
      reason: 'Tela trincada',
      startsOn: '03/12/2026',
      returnOn: '10/12/2026',
    );
    await tester.tap(find.byKey(const Key('maintenance-start')));
    await tester.pumpAndSettle();

    final request = requests.single;
    expect(request.method, 'POST');
    expect(request.url.path, '/tablets/1/maintenance');
    expect(jsonDecode(request.body), {
      'reason': 'Tela trincada',
      'starts_on': '2026-12-03',
      'return_on': '2026-12-10',
    });
    expect(find.byKey(const Key('maintenance-start')), findsNothing);
    expect(results, [true]);
  });

  testWidgets('tells the admin how many bookings were adjusted', (tester) async {
    final requests = <http.Request>[];
    await _open(
      tester,
      _api(requests, 'MAINTENANCE', adjusted: 2, cancelled: 1),
      _tablet('AVAILABLE'),
    );

    await _fill(
      tester,
      reason: 'Tela trincada',
      startsOn: '03/12/2026',
      returnOn: '10/12/2026',
    );
    await tester.tap(find.byKey(const Key('maintenance-start')));
    await tester.pumpAndSettle();

    expect(find.byKey(const Key('maintenance-bookings-summary')), findsOneWidget);
    expect(
      find.text(
        '2 reservas foram ajustadas (1 cancelada por inteiro). '
        'Os professores foram avisados.',
      ),
      findsOneWidget,
    );
  });

  testWidgets('says nothing about bookings when none were affected', (
    tester,
  ) async {
    final requests = <http.Request>[];
    await _open(tester, _api(requests, 'MAINTENANCE'), _tablet('AVAILABLE'));

    await _fill(
      tester,
      reason: 'Tela trincada',
      startsOn: '03/12/2026',
      returnOn: '10/12/2026',
    );
    await tester.tap(find.byKey(const Key('maintenance-start')));
    await tester.pumpAndSettle();

    expect(find.byKey(const Key('maintenance-bookings-summary')), findsNothing);
  });

  testWidgets('ends maintenance of a tablet that is in maintenance', (
    tester,
  ) async {
    final requests = <http.Request>[];
    final results = await _open(
      tester,
      _api(requests, 'AVAILABLE'),
      _tablet('MAINTENANCE', reason: 'Tela trincada'),
    );

    expect(find.text('Tela trincada'), findsOneWidget);
    expect(find.text('10/12/2026'), findsOneWidget);
    await tester.tap(find.byKey(const Key('maintenance-end')));
    await tester.pumpAndSettle();

    expect(requests.single.url.path, '/tablets/1/maintenance/end');
    expect(results, [true]);
  });

  testWidgets('a checked out tablet cannot enter maintenance', (tester) async {
    final requests = <http.Request>[];
    await _open(tester, _api(requests, 'MAINTENANCE'), _tablet('CHECKED_OUT'));

    expect(find.byKey(const Key('maintenance-start')), findsNothing);
    expect(find.byKey(const Key('maintenance-reason')), findsNothing);
    expect(find.textContaining('depois da devolução'), findsOneWidget);
  });
}
