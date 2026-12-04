import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:go_router/go_router.dart';

import '../../core/theme/app_theme.dart';
import '../../core/utils/display.dart';
import '../../services/app_controller.dart';

/// Perfil de quem está com a sessão aberta (professor ou administrador).
///
/// Mostra apenas dados que já existem na sessão; nada aqui altera permissões,
/// que continuam sendo decididas pela API.
class ProfilePage extends StatelessWidget {
  const ProfilePage({required this.controller, super.key});

  final AppController controller;

  void _back(BuildContext context) {
    if (context.canPop()) {
      context.pop();
    } else {
      context.go('/home');
    }
  }

  void _signOut(BuildContext context) {
    final login = controller.loginPath;
    controller.signOut();
    context.go(login);
  }

  @override
  Widget build(BuildContext context) {
    final admin = controller.isAdmin;
    final professor = controller.professor;
    final textTheme = Theme.of(context).textTheme;
    final accent = AppTheme.accentFor(admin);
    final name = controller.displayName;
    final role = admin ? 'Administrador' : 'Professor';
    final details = <(IconData, String, String)>[
      (Icons.person_outline, admin ? 'Usuário' : 'Nome', name),
      (Icons.badge_outlined, 'Perfil de acesso', role),
      if (!admin && professor != null) ...[
        (Icons.numbers_outlined, 'Matrícula', professor.registration),
        (
          Icons.verified_user_outlined,
          'Situação',
          professor.active ? 'Ativo' : 'Inativo',
        ),
        (
          Icons.event_outlined,
          'Cadastrado em',
          formatDateTime(professor.createdAt),
        ),
      ],
    ];
    return Center(
      child: ConstrainedBox(
        constraints: const BoxConstraints(maxWidth: 720),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.stretch,
          children: [
            Row(
              children: [
                IconButton.outlined(
                  key: const Key('profile-back'),
                  tooltip: 'Voltar',
                  onPressed: () => _back(context),
                  icon: const Icon(Icons.arrow_back),
                ),
                const SizedBox(width: AppSpacing.sm),
                Semantics(
                  header: true,
                  child: Text('Perfil', style: textTheme.headlineSmall),
                ),
              ],
            ),
            const SizedBox(height: AppSpacing.lg),
            Container(
              key: const Key('profile-header'),
              padding: const EdgeInsets.all(AppSpacing.lg),
              decoration: BoxDecoration(
                color: accent,
                borderRadius: AppRadius.card,
              ),
              child: Wrap(
                spacing: AppSpacing.lg,
                runSpacing: AppSpacing.md,
                crossAxisAlignment: WrapCrossAlignment.center,
                children: [
                  CircleAvatar(
                    radius: 44,
                    backgroundColor: Colors.white,
                    child: Text(
                      _initials(name),
                      style: textTheme.headlineMedium?.copyWith(
                        color: accent,
                        fontWeight: FontWeight.w700,
                      ),
                    ),
                  ),
                  ConstrainedBox(
                    constraints: const BoxConstraints(maxWidth: 360),
                    child: Column(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                        Text(
                          name,
                          maxLines: 2,
                          overflow: TextOverflow.ellipsis,
                          style: textTheme.titleLarge?.copyWith(
                            color: AppTheme.onBrand,
                          ),
                        ),
                        const SizedBox(height: AppSpacing.xxs),
                        Text(
                          role,
                          style: textTheme.bodyMedium?.copyWith(
                            color: AppTheme.onBrandMuted,
                          ),
                        ),
                        if (!admin && professor != null) ...[
                          const SizedBox(height: AppSpacing.sm),
                          Row(
                            mainAxisSize: MainAxisSize.min,
                            children: [
                              Text(
                                'Matrícula ${professor.registration}',
                                style: textTheme.labelLarge?.copyWith(
                                  color: AppTheme.onBrand,
                                ),
                              ),
                              IconButton(
                                key: const Key('profile-copy-registration'),
                                tooltip: 'Copiar matrícula',
                                color: AppTheme.onBrand,
                                onPressed: () async {
                                  final messenger = ScaffoldMessenger.of(
                                    context,
                                  );
                                  await Clipboard.setData(
                                    ClipboardData(text: professor.registration),
                                  );
                                  messenger.showSnackBar(
                                    const SnackBar(
                                      content: Text('Matrícula copiada.'),
                                    ),
                                  );
                                },
                                icon: const Icon(Icons.copy_outlined, size: 18),
                              ),
                            ],
                          ),
                        ],
                      ],
                    ),
                  ),
                ],
              ),
            ),
            const SizedBox(height: AppSpacing.md),
            Card(
              margin: EdgeInsets.zero,
              child: Column(
                children: [
                  for (var index = 0; index < details.length; index++) ...[
                    if (index > 0) const Divider(height: 1),
                    ListTile(
                      leading: Icon(details[index].$1, color: AppTheme.muted),
                      title: Text(details[index].$2),
                      subtitle: Text(details[index].$3),
                    ),
                  ],
                ],
              ),
            ),
            const SizedBox(height: AppSpacing.md),
            Card(
              margin: EdgeInsets.zero,
              child: Column(
                children: [
                  if (admin) ...[
                    ListTile(
                      key: const Key('profile-settings'),
                      leading: const Icon(Icons.settings_outlined),
                      title: const Text('Configurações'),
                      trailing: const Icon(Icons.chevron_right),
                      onTap: () => context.go('/settings'),
                    ),
                    const Divider(height: 1),
                  ],
                  ListTile(
                    key: const Key('profile-sign-out'),
                    leading: const Icon(
                      Icons.logout,
                      color: AppTheme.danger,
                    ),
                    title: const Text('Sair'),
                    onTap: () => _signOut(context),
                  ),
                ],
              ),
            ),
          ],
        ),
      ),
    );
  }

  static String _initials(String name) {
    final letters = name
        .split(RegExp(r'\s+'))
        .where(
          (word) =>
              word.isNotEmpty &&
              RegExp(r'^\p{L}', unicode: true).hasMatch(word),
        )
        .take(2)
        .map((word) => word[0].toUpperCase())
        .join();
    return letters.isEmpty ? '?' : letters;
  }
}
