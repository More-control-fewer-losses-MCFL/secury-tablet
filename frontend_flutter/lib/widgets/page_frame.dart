import 'package:flutter/material.dart';

import '../core/theme/app_theme.dart';

/// Moldura padrão das páginas: coluna central com largura máxima e margem.
///
/// O shell entrega a largura total da tela; a moldura é aplicada por página.
/// Assim a Início pode estender a faixa colorida até as bordas, o que não
/// seria possível dentro de uma coluna estreita (o conteúdo é cortado nela).
class PageFrame extends StatelessWidget {
  const PageFrame({required this.child, super.key});

  final Widget child;

  static const maxWidth = 1360.0;

  /// Margem em volta do conteúdo: maior em telas largas.
  static double gutterOf(BuildContext context) =>
      MediaQuery.sizeOf(context).width >= 1180 ? AppSpacing.xl : AppSpacing.md;

  @override
  Widget build(BuildContext context) => Align(
    alignment: Alignment.topCenter,
    child: ConstrainedBox(
      constraints: const BoxConstraints(maxWidth: maxWidth),
      child: Padding(
        padding: EdgeInsets.all(gutterOf(context)),
        child: child,
      ),
    ),
  );
}
