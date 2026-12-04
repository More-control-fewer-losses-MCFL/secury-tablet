import 'package:flutter/material.dart';
import 'package:go_router/go_router.dart';

import '../../core/theme/app_theme.dart';
import '../../core/widgets/glass_button.dart';
import '../../core/widgets/glass_surface.dart';
import '../../services/app_controller.dart';
import '../../widgets/page_frame.dart';

class PortalShortcut {
  const PortalShortcut(this.label, this.icon, this.path);
  final String label;
  final IconData icon;
  final String path;
}

/// Presentation of the authenticated profile; permissions remain in the API.
///
/// Faixa de destaque: continua a barra do topo na mesma cor (azul para o
/// administrador, verde para o professor) e ocupa a largura toda da tela, com
/// os cantos de baixo arredondados. Identidade e atalhos à esquerda, resumo do
/// armário em vidro escuro à direita.
class PortalWelcome extends StatelessWidget {
  const PortalWelcome({
    required this.controller,
    required this.summary,
    required this.detail,
    required this.shortcuts,
    required this.onRefresh,
    super.key,
  });

  final AppController controller;
  final String summary;
  final String detail;
  final List<PortalShortcut> shortcuts;
  final VoidCallback onRefresh;

  @override
  Widget build(BuildContext context) {
    final admin = controller.isAdmin;
    final textTheme = Theme.of(context).textTheme;
    final size = MediaQuery.sizeOf(context);
    final narrow = size.width < 600;
    // Em telas altas a faixa chega perto de metade da altura (barra incluída).
    final minHeight = narrow ? 0.0 : (size.height * .40 - 150).clamp(0.0, 300.0);
    return Stack(
      key: const Key('portal-welcome'),
      clipBehavior: Clip.none,
      children: [
        // Fundo que sai da coluna central até as bordas da tela e sobe até
        // encostar na barra, que tem a mesma cor (o shell entrega largura
        // total na Início, então nada corta o fundo).
        Positioned(
          left: -size.width,
          right: -size.width,
          top: -PageFrame.gutterOf(context),
          bottom: -AppSpacing.xl,
          child: DecoratedBox(
            decoration: BoxDecoration(
              color: AppTheme.accentFor(admin),
              borderRadius: const BorderRadius.vertical(
                bottom: Radius.circular(32),
              ),
            ),
          ),
        ),
        ConstrainedBox(
          constraints: BoxConstraints(minHeight: minHeight),
          child: Padding(
            padding: EdgeInsets.symmetric(
              vertical: narrow ? AppSpacing.md : AppSpacing.lg,
            ),
            child: LayoutBuilder(
          builder: (context, constraints) {
            // Narrow screens drop the overview card: its numbers are repeated
            // right below (metrics / balance), so the band stays short.
            final compact = constraints.maxWidth < 600;
            final refreshTooltip = admin
                ? 'Atualizar painel'
                : 'Atualizar meus dados';
            final eyebrow = Text(
              admin
                  ? 'SECURY TABLET / ADMINISTRAÇÃO'
                  : 'SECURY TABLET / PROFESSOR',
              style: textTheme.labelSmall?.copyWith(
                color: AppTheme.onBrandMuted,
              ),
            );
            final shortcutButtons = [
              for (final shortcut in shortcuts)
                GlassButton(
                  onPressed: () => context.go(shortcut.path),
                  icon: shortcut.icon,
                  label: shortcut.label,
                ),
            ];
            final identity = Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                if (compact)
                  Row(
                    children: [
                      Expanded(child: eyebrow),
                      IconButton(
                        tooltip: refreshTooltip,
                        onPressed: onRefresh,
                        color: AppTheme.onBrand,
                        icon: const Icon(Icons.refresh_outlined, size: 20),
                      ),
                    ],
                  )
                else
                  eyebrow,
                const SizedBox(height: AppSpacing.sm),
                Semantics(
                  header: true,
                  child: Text(
                    admin
                        ? 'Seu espaço de gestão.'
                        : 'Seu espaço de professor.',
                    style: textTheme.headlineSmall?.copyWith(
                      color: AppTheme.onBrand,
                    ),
                  ),
                ),
                const SizedBox(height: AppSpacing.xs),
                Text(
                  'Olá, ${controller.displayName}',
                  style: textTheme.titleMedium?.copyWith(
                    color: AppTheme.onBrand,
                  ),
                ),
                Text(
                  admin
                      ? 'Perfil administrativo'
                      : 'Matrícula: ${controller.professor?.registration ?? '—'}',
                  style: textTheme.bodySmall?.copyWith(
                    color: AppTheme.onBrandMuted,
                  ),
                ),
                const SizedBox(height: AppSpacing.md),
                if (compact)
                  SingleChildScrollView(
                    scrollDirection: Axis.horizontal,
                    child: Row(
                      children: [
                        for (final button in shortcutButtons) ...[
                          button,
                          const SizedBox(width: AppSpacing.xs),
                        ],
                      ],
                    ),
                  )
                else
                  Wrap(
                    spacing: AppSpacing.xs,
                    runSpacing: AppSpacing.xs,
                    children: shortcutButtons,
                  ),
              ],
            );
            final overview = GlassSurface(
              key: const ValueKey('portal-overview-glass'),
              tone: GlassTone.dark,
              fallbackColor: AppTheme.backdropFor(admin).first,
              borderRadius: AppRadius.card,
              shadows: AppShadows.soft,
              padding: const EdgeInsets.fromLTRB(
                AppSpacing.lg,
                AppSpacing.md,
                AppSpacing.xs,
                AppSpacing.lg,
              ),
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Row(
                    children: [
                      Expanded(
                        child: Text(
                          admin ? 'Visão do armário' : 'Seu atendimento',
                          style: textTheme.labelLarge?.copyWith(
                            color: AppTheme.onBrandMuted,
                          ),
                        ),
                      ),
                      IconButton(
                        tooltip: refreshTooltip,
                        onPressed: onRefresh,
                        color: AppTheme.onBrand,
                        icon: const Icon(Icons.refresh_outlined, size: 20),
                      ),
                    ],
                  ),
                  Padding(
                    padding: const EdgeInsets.only(right: AppSpacing.md),
                    child: Column(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                        Text(
                          summary,
                          style: textTheme.titleLarge?.copyWith(
                            color: AppTheme.onBrand,
                            fontWeight: FontWeight.w700,
                            fontFeatures: AppTheme.tabularFigures,
                          ),
                        ),
                        const SizedBox(height: AppSpacing.xs),
                        Text(
                          detail,
                          style: textTheme.bodySmall?.copyWith(
                            color: AppTheme.onBrandMuted,
                          ),
                        ),
                      ],
                    ),
                  ),
                ],
              ),
            );
            if (constraints.maxWidth >= 840 &&
                MediaQuery.textScalerOf(context).scale(1) <= 1.3) {
              return Row(
                crossAxisAlignment: CrossAxisAlignment.center,
                children: [
                  Expanded(flex: 3, child: identity),
                  const SizedBox(width: AppSpacing.xl),
                  Expanded(flex: 2, child: overview),
                ],
              );
            }
            if (compact) return identity;
            return Column(
              crossAxisAlignment: CrossAxisAlignment.stretch,
              children: [
                identity,
                const SizedBox(height: AppSpacing.lg),
                overview,
              ],
            );
          },
            ),
          ),
        ),
      ],
    );
  }
}
