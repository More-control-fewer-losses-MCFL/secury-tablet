import 'package:flutter/material.dart';

import '../../core/network/api_exception.dart';
import '../../core/theme/app_theme.dart';
import '../../core/utils/display.dart';
import '../../models/system_models.dart';
import '../../services/system_api.dart';
import '../../widgets/common_widgets.dart';

/// Detalhe de um tablet para o admin: coloca em manutenção (com motivo) ou encerra.
/// Devolve `true` quando algo mudou, para a lista recarregar.
Future<bool?> showTabletMaintenanceDialog(
  BuildContext context, {
  required SystemApi api,
  required Tablet tablet,
}) => showDialog<bool>(
  context: context,
  builder: (context) => _TabletMaintenanceDialog(api: api, tablet: tablet),
);

class _TabletMaintenanceDialog extends StatefulWidget {
  const _TabletMaintenanceDialog({required this.api, required this.tablet});
  final SystemApi api;
  final Tablet tablet;

  @override
  State<_TabletMaintenanceDialog> createState() =>
      _TabletMaintenanceDialogState();
}

class _TabletMaintenanceDialogState extends State<_TabletMaintenanceDialog> {
  final reasonController = TextEditingController();
  bool saving = false;
  String? error;

  Tablet get tablet => widget.tablet;
  bool get inMaintenance => tablet.status == 'MAINTENANCE';
  bool get checkedOut => tablet.status == 'CHECKED_OUT';

  @override
  void initState() {
    super.initState();
    reasonController.text = tablet.maintenanceReason ?? '';
  }

  @override
  void dispose() {
    reasonController.dispose();
    super.dispose();
  }

  Future<void> _run(Future<Tablet> Function() action) async {
    if (saving) return;
    setState(() {
      saving = true;
      error = null;
    });
    try {
      await action();
      if (mounted) Navigator.pop(context, true);
    } on ApiException catch (exception) {
      if (mounted) setState(() => error = exception.message);
    } on FormatException catch (exception) {
      if (mounted) setState(() => error = exception.message);
    } finally {
      if (mounted) setState(() => saving = false);
    }
  }

  void _start() {
    final reason = reasonController.text.trim();
    if (reason.length < 3) {
      setState(() => error = 'Informe o motivo da manutenção.');
      return;
    }
    _run(() => widget.api.startMaintenance(tablet.id, reason));
  }

  @override
  Widget build(BuildContext context) {
    final textTheme = Theme.of(context).textTheme;
    return AlertDialog(
      title: Text(tablet.assetCode),
      content: SizedBox(
        width: 420,
        child: Column(
          mainAxisSize: MainAxisSize.min,
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Row(
              children: [
                StatusPill(
                  tabletStatusLabel(tablet.status),
                  color: tabletStatusColor(tablet.status),
                ),
                const SizedBox(width: AppSpacing.sm),
                Text(
                  'Atualizado ${formatDateTime(tablet.updatedAt)}',
                  style: textTheme.bodySmall,
                ),
              ],
            ),
            const SizedBox(height: AppSpacing.md),
            if (checkedOut)
              const Text(
                'Este tablet está retirado. Ele só pode entrar em manutenção '
                'depois da devolução.',
              )
            else ...[
              if (inMaintenance && tablet.maintenanceSince != null) ...[
                Text(
                  'Em manutenção desde '
                  '${formatDateTime(tablet.maintenanceSince!)}',
                  style: textTheme.bodySmall,
                ),
                const SizedBox(height: AppSpacing.sm),
              ],
              TextField(
                key: const Key('maintenance-reason'),
                controller: reasonController,
                enabled: !saving,
                maxLength: 200,
                maxLines: 3,
                minLines: 2,
                decoration: InputDecoration(
                  labelText: 'Motivo da manutenção',
                  hintText: 'Ex.: tela trincada, não carrega',
                  helperText: inMaintenance
                      ? 'Você pode corrigir o motivo e salvar.'
                      : null,
                ),
              ),
            ],
            if (error != null) ...[
              const SizedBox(height: AppSpacing.sm),
              InlineNotice(message: error!),
            ],
          ],
        ),
      ),
      actions: [
        TextButton(
          onPressed: saving ? null : () => Navigator.pop(context, false),
          child: const Text('Fechar'),
        ),
        if (inMaintenance) ...[
          OutlinedButton(
            key: const Key('maintenance-end'),
            onPressed: saving
                ? null
                : () => _run(() => widget.api.endMaintenance(tablet.id)),
            child: const Text('Encerrar manutenção'),
          ),
          FilledButton(
            key: const Key('maintenance-save'),
            onPressed: saving ? null : _start,
            child: const Text('Salvar motivo'),
          ),
        ] else if (!checkedOut)
          FilledButton(
            key: const Key('maintenance-start'),
            onPressed: saving ? null : _start,
            child: const Text('Colocar em manutenção'),
          ),
      ],
    );
  }
}
