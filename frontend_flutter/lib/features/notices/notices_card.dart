import 'package:flutter/material.dart';

import '../../core/theme/app_theme.dart';
import '../../core/utils/display.dart';
import '../../models/schedule_models.dart';
import '../../services/system_api.dart';
import '../../widgets/common_widgets.dart';

/// Avisos do professor (ex.: reserva reduzida porque um tablet entrou em
/// manutenção). Só aparece quando há aviso não lido; qualquer falha ao buscar
/// é silenciosa, porque o aviso é um complemento e não pode atrapalhar a tela.
class NoticesCard extends StatefulWidget {
  const NoticesCard({required this.api, super.key});
  final SystemApi api;

  @override
  State<NoticesCard> createState() => _NoticesCardState();
}

class _NoticesCardState extends State<NoticesCard> {
  NoticeList? notices;
  bool busy = false;

  @override
  void initState() {
    super.initState();
    _load();
  }

  Future<void> _load() async {
    try {
      final result = await widget.api.notices(unreadOnly: true);
      if (mounted) setState(() => notices = result);
    } catch (_) {
      if (mounted) setState(() => notices = null);
    }
  }

  Future<void> _run(Future<void> Function() action) async {
    if (busy) return;
    setState(() => busy = true);
    try {
      await action();
    } catch (_) {
      // O servidor continua sendo a fonte da verdade: recarregar mostra o estado real.
    }
    if (mounted) setState(() => busy = false);
    await _load();
  }

  @override
  Widget build(BuildContext context) {
    final current = notices;
    if (current == null || current.items.isEmpty) return const SizedBox.shrink();
    final textTheme = Theme.of(context).textTheme;
    final count = current.unread;
    return Padding(
      padding: const EdgeInsets.only(bottom: AppSpacing.lg),
      child: SectionCard(
        accent: AppTheme.warning,
        padding: const EdgeInsets.all(AppSpacing.lg),
        child: Column(
          key: const Key('notices-card'),
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            SectionTitle(
              count == 1 ? '1 aviso novo' : '$count avisos novos',
              action: count > 1
                  ? TextButton(
                      key: const Key('notices-read-all'),
                      onPressed: busy
                          ? null
                          : () => _run(widget.api.markAllNoticesRead),
                      child: const Text('Marcar todos como lidos'),
                    )
                  : null,
            ),
            const SizedBox(height: AppSpacing.sm),
            for (final notice in current.items)
              Padding(
                padding: const EdgeInsets.only(bottom: AppSpacing.sm),
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Text(notice.title, style: textTheme.titleSmall),
                    const SizedBox(height: AppSpacing.xxs),
                    Text(notice.message, style: textTheme.bodyMedium),
                    const SizedBox(height: AppSpacing.xxs),
                    Row(
                      children: [
                        Expanded(
                          child: Text(
                            formatDateTime(notice.createdAt),
                            style: textTheme.bodySmall?.copyWith(
                              color: AppTheme.muted,
                            ),
                          ),
                        ),
                        TextButton(
                          key: Key('notice-read-${notice.id}'),
                          onPressed: busy
                              ? null
                              : () => _run(
                                  () => widget.api.markNoticeRead(notice.id),
                                ),
                          child: const Text('Marcar como lido'),
                        ),
                      ],
                    ),
                  ],
                ),
              ),
          ],
        ),
      ),
    );
  }
}
