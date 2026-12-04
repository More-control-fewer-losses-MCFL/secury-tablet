import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:frontend_flutter/core/routing/app_router.dart';
import 'package:frontend_flutter/core/theme/app_theme.dart';
import 'package:frontend_flutter/services/app_controller.dart';

import 'responsive_flows_test.dart' show createResponsiveApi;

void main() {
  for (final admin in [true, false]) {
    testWidgets('${admin ? 'admin' : 'professor'} opens the profile page', (
      tester,
    ) async {
      tester.view.physicalSize = const Size(1440, 1000);
      tester.view.devicePixelRatio = 1;
      addTearDown(tester.view.reset);
      final controller = AppController(createResponsiveApi());
      if (admin) {
        await controller.loginAdmin('admin', 'fictional-password');
      } else {
        await controller.identify('DEADBEEF');
      }
      final router = createAppRouter(controller);
      router.go('/home');
      await tester.pumpWidget(
        MaterialApp.router(theme: AppTheme.light, routerConfig: router),
      );
      await tester.pumpAndSettle();

      await tester.tap(find.byKey(const ValueKey('portal-profile-button')));
      await tester.pumpAndSettle();

      expect(find.byKey(const Key('profile-header')), findsOneWidget);
      expect(find.text('Perfil'), findsWidgets);
      expect(
        find.byKey(const Key('profile-settings')),
        admin ? findsOneWidget : findsNothing,
      );
      expect(find.byKey(const Key('profile-sign-out')), findsOneWidget);

      await tester.pumpWidget(const SizedBox());
      router.dispose();
      controller.dispose();
      await tester.pump();
    });
  }
}
