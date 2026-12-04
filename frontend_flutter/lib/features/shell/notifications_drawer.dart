import 'package:flutter/material.dart';
import 'package:go_router/go_router.dart';

import '../../core/theme/app_theme.dart';
import '../../core/utils/display.dart';
import '../../models/admin_monitoring.dart';
import '../../models/schedule_models.dart';
import '../../services/app_controller.dart';
import '../../widgets/common_widgets.dart';

/// Painel lateral do sino. O professor vê os avisos de agendamento (novos e
/// anteriores); o administrador vê os alertas recentes do armário.
///
/// O painel só é montado quando aberto, então os dados são buscados a cada
/// abertura e nunca ficam desatualizados.
class NotificationsDrawer extends StatefulWidget {
  const NotificationsDrawer({
    required this.controller,
    required this.onUnreadChanged,
    super.key,
  });

  final AppController controller;

  /// Avisa o sino quantos avisos novos restam depois de marcar como lido.
  final ValueChanged<int> onUnreadChanged;

  @override
  State<NotificationsDrawer> createState() => _NotificationsDrawerState();
}

class _NotificationsDrawerState extends State<NotificationsDrawer> {
  bool showPrevious = false;
  bool busy = false;
  late Future<NoticeList> notices;
  late Future<List<AlertRecord>> alerts;

  bool get admin => widget.controller.isAdmin;

  @override
  void initState() {
    super.initState();
    notices = _loadNotices();
    alerts = _loadAlerts();
  }

  Future<NoticeList> _loadNotices() async {
    if (admin) return const NoticeList(unread: 0, items: []);
    final result = await widget.controller.api.notices();
    widget.onUnreadChanged(result.unread);
    return result;
  }

  Future<List<AlertRecord>> _loadAlerts() async {
    if (!admin) return const [];
    return widget.controller.api.adminAlerts(limit: 10);
  }

  void _reload() => setState(() {
    notices = _loadNotices();
    alerts = _loadAlerts();
  });

  Future<void> _run(Future<void> Function() action) async {
    if (busy) return;
    setState(() => busy = true);
    try {
      await action();
    } catch (_) {
      // O servidor é a fonte da verdade: recarregar mostra o estado real.
    }
    if (!mounted) return;
    setState(() => busy = false);
    _reload();
  }

  void _close() => Navigator.of(context).pop();

  @override
  Widget build(BuildContext context) {
    final textTheme = Theme.of(context).textTheme;
    return Drawer(
      width: 420,
      backgroundColor: Colors.white,
      surfaceTintColor: Colors.transparent,
      child: SafeArea(
        child: Column(
          key: const Key('notifications-drawer'),
          crossAxisAlignment: CrossAxisAlignment.stretch,
          children: [
            Padding(
              padding: const EdgeInsets.fromLTRB(
                AppSpacing.lg,
                AppSpacing.md,
                AppSpacing.xs,
                AppSpacing.xs,
              ),
              child: Row(
                children: [
                  Expanded(
                    child: Semantics(
                      header: true,
                      child: Text('Notificações', style: textTheme.titleLarge),
                    ),
                  ),
                  IconButton(
                    tooltip: 'Fechar notificações',
                    onPressed: _close,
                    icon: const Icon(Icons.close),
                  ),
                ],
              ),
            ),
            Padding(
              padding: const EdgeInsets.symmetric(horizontal: AppSpacing.lg),
              child: Wrap(
                spacing: AppSpacing.xs,
                children: admin
                    ? [
                        ChoiceChip(
                          label: const Text('Alertas'),
                          selected: true,
                          onSelected: (_) {},
                        ),
                      ]
                    : [
                        ChoiceChip(
                          key: const Key('notifications-tab-new'),
                          label: const Text('Novos'),
                          selected: !showPrevious,
                          onSelected: (_) =>
                              setState(() => showPrevious = false),
                        ),
                        ChoiceChip(
                          key: const Key('notifications-tab-previous'),
                          label: const Text('Anteriores'),
                          selected: showPrevious,
                          onSelected: (_) =>
                              setState(() => showPrevious = true),
                        ),
                      ],
              ),
            ),
            const SizedBox(height: AppSpacing.sm),
            const Divider(height: 1),
            Expanded(child: admin ? _alertsList() : _noticesList()),
          ],
        ),
      ),
    );
  }

  Widget _noticesList() => FutureBuilder<NoticeList>(
    future: notices,
    builder: (context, snapshot) {
      if (snapshot.hasError) {
        return Padding(
          padding: const EdgeInsets.all(AppSpacing.lg),
          child: ErrorPanel(
            message: 'Não foi possível buscar seus avisos.',
            onRetry: _reload,
          ),
        );
      }
      if (!snapshot.hasData) {
        return const Center(child: CircularProgressIndicator());
      }
      final items = snapshot.requireData.items
          .where((notice) => notice.read == showPrevious)
          .toList();
      if (items.isEmpty) {
        return StateMessage(
          message: showPrevious
              ? 'Nenhum aviso anterior.'
              : 'Você não tem avisos novos.',
          icon: Icons.notifications_none_outlined,
        );
      }
      final textTheme = Theme.of(context).textTheme;
      return ListView(
        padding: const EdgeInsets.all(AppSpacing.md),
        children: [
          if (!showPrevious && items.length > 1)
            Align(
              alignment: Alignment.centerRight,
              child: TextButton(
                key: const Key('drawer-read-all'),
                onPressed: busy
                    ? null
                    : () => _run(widget.controller.api.markAllNoticesRead),
                child: const Text('Marcar todos como lidos'),
              ),
            ),
          for (final notice in items)
            Card(
              margin: const EdgeInsets.only(bottom: AppSpacing.xs),
              elevation: 0,
              color: AppTheme.surfaceMuted,
              shape: const RoundedRectangleBorder(
                borderRadius: AppRadius.card,
                side: BorderSide(color: AppTheme.border),
              ),
              child: Padding(
                padding: const EdgeInsets.all(AppSpacing.md),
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
                              fontFeatures: AppTheme.tabularFigures,
                            ),
                          ),
                        ),
                        if (!notice.read)
                          TextButton(
                            key: Key('drawer-notice-read-${notice.id}'),
                            onPressed: busy
                                ? null
                                : () => _run(
                                    () => widget.controller.api.markNoticeRead(
                                      notice.id,
                                    ),
                                  ),
                            child: const Text('Marcar como lido'),
                          ),
                      ],
                    ),
                  ],
                ),
              ),
            ),
        ],
      );
    },
  );

  Widget _alertsList() => FutureBuilder<List<AlertRecord>>(
    future: alerts,
    builder: (context, snapshot) {
      if (snapshot.hasError) {
        return Padding(
          padding: const EdgeInsets.all(AppSpacing.lg),
          child: ErrorPanel(
            message: 'Falha ao consultar os alertas. Verifique sua sessão.',
            onRetry: _reload,
          ),
        );
      }
      if (!snapshot.hasData) {
        return const Center(child: CircularProgressIndicator());
      }
      final events = snapshot.requireData;
      final textTheme = Theme.of(context).textTheme;
      return ListView(
        padding: const EdgeInsets.all(AppSpacing.md),
        children: [
          if (events.isEmpty)
            const StateMessage(
              message: 'Nenhuma ocorrência crítica registrada.',
              icon: Icons.verified_outlined,
              color: AppTheme.success,
            )
          else
            for (final event in events)
              ListTile(
                contentPadding: const EdgeInsets.symmetric(
                  horizontal: AppSpacing.xs,
                ),
                leading: Icon(
                  Icons.report_gmailerrorred_outlined,
                  color: event.severity == 'high'
                      ? AppTheme.danger
                      : AppTheme.warning,
                ),
                title: Text(event.title, style: textTheme.titleSmall),
                subtitle: Text(
                  formatDateTime(event.occurredAt),
                  style: textTheme.bodySmall?.copyWith(
                    fontFeatures: AppTheme.tabularFigures,
                  ),
                ),
              ),
          const SizedBox(height: AppSpacing.md),
          FilledButton.icon(
            key: const Key('drawer-open-alerts'),
            onPressed: () {
              _close();
              context.go('/alerts');
            },
            icon: const Icon(Icons.notifications_active_outlined),
            label: const Text('Abrir central de alertas'),
          ),
        ],
      );
    },
  );
}
