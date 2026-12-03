import 'dart:convert';

import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:frontend_flutter/features/teachers/professor_detail_dialog.dart';
import 'package:frontend_flutter/features/teachers/professor_form_dialog.dart';
import 'package:frontend_flutter/models/system_models.dart';
import 'package:frontend_flutter/services/system_api.dart';
import 'package:http/http.dart' as http;
import 'package:http/testing.dart';

const _detail = {
  'id': 7,
  'name': 'Ana Teste',
  'registration': 'P-007',
  'active': true,
  'created_at': '2026-12-01T10:00:00Z',
  'masked_badge': '***0123',
  'email': 'ana@escola.example',
  'username': null,
  'pending_tablets': 0,
  'badge_revision': 'rev-1',
};

SystemApi _api(
  List<http.Request> requests, {
  int deleteStatus = 204,
  Map<String, Object?> detail = _detail,
}) => SystemApi(
  baseUrl: 'http://test.local',
  httpClient: MockClient((request) async {
    requests.add(request);
    if (request.url.path == '/admin/professors/7/delete') {
      return http.Response(
        deleteStatus == 204
            ? ''
            : jsonEncode({
                'code': 'ProfessorDeletionBlockedError',
                'detail': 'x',
              }),
        deleteStatus,
        headers: {'content-type': 'application/json'},
      );
    }
    if (request.url.path == '/admin/professors') {
      return http.Response(
        jsonEncode({..._detail, 'id': 8}),
        201,
        headers: {'content-type': 'application/json'},
      );
    }
    return http.Response(
      jsonEncode(detail),
      200,
      headers: {'content-type': 'application/json'},
    );
  }),
);

Future<void> _open(WidgetTester tester, Widget Function(BuildContext) dialog) async {
  await tester.pumpWidget(
    MaterialApp(
      home: Builder(
        builder: (context) => Scaffold(
          body: Center(
            child: ElevatedButton(
              onPressed: () => showDialog<void>(
                context: context,
                builder: dialog,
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
}

FilledButton _submit(WidgetTester tester) => tester.widget<FilledButton>(
  find.byKey(const Key('professor-delete-submit')),
);

void main() {
  testWidgets('shows the contact email in the professor record', (
    tester,
  ) async {
    await _open(
      tester,
      (_) => ProfessorDetailDialog(api: _api([]), id: 7),
    );
    expect(find.textContaining('ana@escola.example'), findsOneWidget);
  });

  testWidgets('a professor without email is flagged in the record', (
    tester,
  ) async {
    await _open(
      tester,
      (_) => ProfessorDetailDialog(
        api: _api([], detail: {..._detail, 'email': null}),
        id: 7,
      ),
    );
    expect(find.textContaining('Sem e-mail de contato'), findsOneWidget);
  });

  testWidgets('delete needs the typed registration before it is enabled', (
    tester,
  ) async {
    final requests = <http.Request>[];
    await _open(
      tester,
      (_) => ProfessorDetailDialog(api: _api(requests), id: 7),
    );

    await tester.ensureVisible(find.byKey(const Key('professor-delete')));
    await tester.tap(find.byKey(const Key('professor-delete')));
    await tester.pumpAndSettle();
    expect(_submit(tester).onPressed, isNull);

    await tester.enterText(
      find.byKey(const Key('professor-delete-confirm')),
      'P-999',
    );
    await tester.pump();
    expect(_submit(tester).onPressed, isNull);

    await tester.enterText(
      find.byKey(const Key('professor-delete-confirm')),
      'p-007',
    );
    await tester.pump();
    expect(_submit(tester).onPressed, isNotNull);
    expect(
      requests.where((request) => request.url.path.endsWith('/delete')),
      isEmpty,
    );
  });

  testWidgets('confirmed delete is sent and closes the record', (tester) async {
    final requests = <http.Request>[];
    await _open(
      tester,
      (_) => ProfessorDetailDialog(api: _api(requests), id: 7),
    );

    await tester.ensureVisible(find.byKey(const Key('professor-delete')));
    await tester.tap(find.byKey(const Key('professor-delete')));
    await tester.pumpAndSettle();
    await tester.enterText(
      find.byKey(const Key('professor-delete-confirm')),
      'P-007',
    );
    await tester.pump();
    await tester.tap(find.byKey(const Key('professor-delete-submit')));
    await tester.pumpAndSettle();

    final request = requests.singleWhere(
      (request) => request.url.path == '/admin/professors/7/delete',
    );
    expect(request.method, 'POST');
    expect(jsonDecode(request.body), {'registration': 'P-007'});
    expect(find.text('Ficha do professor'), findsNothing);
    expect(find.text('Ana Teste'), findsNothing);
  });

  testWidgets('a refused delete shows the reason and keeps the record', (
    tester,
  ) async {
    await _open(
      tester,
      (_) => ProfessorDetailDialog(api: _api([], deleteStatus: 409), id: 7),
    );

    await tester.ensureVisible(find.byKey(const Key('professor-delete')));
    await tester.tap(find.byKey(const Key('professor-delete')));
    await tester.pumpAndSettle();
    await tester.enterText(
      find.byKey(const Key('professor-delete-confirm')),
      'P-007',
    );
    await tester.pump();
    await tester.tap(find.byKey(const Key('professor-delete-submit')));
    await tester.pumpAndSettle();

    expect(find.textContaining('Registre a devolução antes'), findsOneWidget);
    expect(find.text('Ana Teste'), findsOneWidget);
  });

  testWidgets('a new professor needs a valid contact email', (tester) async {
    final requests = <http.Request>[];
    await _open(tester, (_) => ProfessorFormDialog(api: _api(requests)));

    await tester.enterText(find.byType(TextFormField).at(0), 'Novo Docente');
    await tester.enterText(find.byType(TextFormField).at(1), 'N-1');
    await tester.tap(find.text('Salvar cadastro'));
    await tester.pumpAndSettle();
    expect(find.text('Informe o e-mail de contato.'), findsOneWidget);

    await tester.enterText(find.byKey(const Key('professor-email')), 'sem-arroba');
    await tester.tap(find.text('Salvar cadastro'));
    await tester.pumpAndSettle();
    expect(find.text('Informe um e-mail válido.'), findsOneWidget);
    expect(requests, isEmpty);
  });

  testWidgets('editing keeps working for a professor that has no email yet', (
    tester,
  ) async {
    final requests = <http.Request>[];
    final professor = Professor(
      id: 7,
      name: 'Ana Teste',
      registration: 'P-007',
      active: true,
      createdAt: DateTime.utc(2026, 12, 1),
    );
    await _open(
      tester,
      (_) => ProfessorFormDialog(api: _api(requests), professor: professor),
    );

    await tester.tap(find.text('Salvar cadastro'));
    await tester.pumpAndSettle();

    final request = requests.singleWhere(
      (request) => request.url.path == '/admin/professors/7/details',
    );
    expect(jsonDecode(request.body), {
      'name': 'Ana Teste',
      'registration': 'P-007',
    });
  });

  testWidgets('editing sends the email when one is typed', (tester) async {
    final requests = <http.Request>[];
    final professor = Professor(
      id: 7,
      name: 'Ana Teste',
      registration: 'P-007',
      active: true,
      createdAt: DateTime.utc(2026, 12, 1),
    );
    await _open(
      tester,
      (_) => ProfessorFormDialog(api: _api(requests), professor: professor),
    );

    await tester.enterText(
      find.byKey(const Key('professor-email')),
      'Ana@Escola.example',
    );
    await tester.tap(find.text('Salvar cadastro'));
    await tester.pumpAndSettle();

    final request = requests.singleWhere(
      (request) => request.url.path == '/admin/professors/7/details',
    );
    expect(jsonDecode(request.body)['email'], 'Ana@Escola.example');
  });
}
