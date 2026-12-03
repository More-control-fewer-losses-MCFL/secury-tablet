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
  maintenanceSince: reason == null ? null : DateTime(2026, 12, 3, 9),
);

SystemApi _api(List<http.Request> requests, String status) => SystemApi(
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
        'maintenance_since': status == 'MAINTENANCE'
            ? '2026-12-03T10:00:00Z'
            : null,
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

void main() {
  testWidgets('reason is required before sending a tablet to maintenance', (
    tester,
  ) async {
    final requests = <http.Request>[];
    await _open(tester, _api(requests, 'MAINTENANCE'), _tablet('AVAILABLE'));

    await tester.tap(find.byKey(const Key('maintenance-start')));
    await tester.pumpAndSettle();

    expect(find.text('Informe o motivo da manutenção.'), findsOneWidget);
    expect(requests, isEmpty);
  });

  testWidgets('starts maintenance with the reason and closes the dialog', (
    tester,
  ) async {
    final requests = <http.Request>[];
    final results = await _open(
      tester,
      _api(requests, 'MAINTENANCE'),
      _tablet('AVAILABLE'),
    );

    await tester.enterText(
      find.byKey(const Key('maintenance-reason')),
      'Tela trincada',
    );
    await tester.tap(find.byKey(const Key('maintenance-start')));
    await tester.pumpAndSettle();

    final request = requests.single;
    expect(request.method, 'POST');
    expect(request.url.path, '/tablets/1/maintenance');
    expect(jsonDecode(request.body), {'reason': 'Tela trincada'});
    expect(find.byKey(const Key('maintenance-start')), findsNothing);
    expect(results, [true]);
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
