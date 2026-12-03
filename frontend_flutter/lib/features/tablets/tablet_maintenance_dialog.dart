import 'package:flutter/material.dart';

import '../../core/network/api_exception.dart';
import '../../core/theme/app_theme.dart';
import '../../core/utils/display.dart';
import '../../models/system_models.dart';
import '../../services/system_api.dart';
import '../../widgets/common_widgets.dart';

/// Detalhe de um tablet para o admin: coloca em manutenção (motivo, saída e
/// devolução prevista, tudo obrigatório) ou confirma a devolução.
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
  final startsController = TextEditingController();
  final returnController = TextEditingController();
  bool saving = false;
  String? error;

  Tablet get tablet => widget.tablet;
  bool get inMaintenance => tablet.status == 'MAINTENANCE';
  bool get checkedOut => tablet.status == 'CHECKED_OUT';

  @override
  void initState() {
    super.initState();
    reasonController.text = tablet.maintenanceReason ?? '';
    // A saída costuma ser hoje; a devolução prevista o admin precisa informar.
    startsController.text = formatDate(tablet.maintenanceStartsOn ?? DateTime.now());
    final returnOn = tablet.maintenanceReturnOn;
    if (returnOn != null) returnController.text = formatDate(returnOn);
  }

  @override
  void dispose() {
    startsController.dispose();
    returnController.dispose();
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
      final saved = await action();
      if (!mounted) return;
      if (saved.adjustedBookings > 0) {
        // O aviso fica na tela da lista, depois que esta janela fechar.
        ScaffoldMessenger.maybeOf(context)?.showSnackBar(
          SnackBar(
            key: const Key('maintenance-bookings-summary'),
            duration: const Duration(seconds: 12),
            content: Text(_bookingsSummary(saved)),
          ),
        );
      }
      Navigator.pop(context, true);
    } on ApiException catch (exception) {
      if (mounted) setState(() => error = exception.message);
    } on FormatException catch (exception) {
      if (mounted) setState(() => error = exception.message);
    } finally {
      if (mounted) setState(() => saving = false);
    }
  }

  String _bookingsSummary(Tablet saved) {
    final adjusted = saved.adjustedBookings;
    final cancelled = saved.cancelledBookings;
    final text = adjusted == 1
        ? '1 reserva foi ajustada'
        : '$adjusted reservas foram ajustadas';
    final extra = cancelled == 0
        ? ''
        : cancelled == 1
        ? ' (1 cancelada por inteiro)'
        : ' ($cancelled canceladas por inteiro)';
    return '$text$extra. Os professores foram avisados.';
  }

  Future<void> _pick(TextEditingController controller) async {
    final now = DateTime.now();
    final picked = await showDatePicker(
      context: context,
      initialDate: parseDate(controller.text) ?? now,
      firstDate: DateTime(now.year - 1),
      lastDate: DateTime(now.year + 2),
    );
    if (picked != null) controller.text = formatDate(picked);
  }

  void _start() {
    final reason = reasonController.text.trim();
    if (reason.length < 3) {
      setState(() => error = 'Informe o motivo da manutenção.');
      return;
    }
    if (startsController.text.trim().isEmpty) {
      setState(() => error = 'Informe a data de saída.');
      return;
    }
    if (returnController.text.trim().isEmpty) {
      setState(() => error = 'Informe a devolução prevista.');
      return;
    }
    final startsOn = parseDate(startsController.text);
    final returnOn = parseDate(returnController.text);
    if (startsOn == null || returnOn == null) {
      setState(() => error = 'Data inválida. Use dd/mm/aaaa.');
      return;
    }
    if (returnOn.isBefore(startsOn)) {
      setState(
        () => error = 'A devolução prevista não pode ser antes da saída.',
      );
      return;
    }
    _run(
      () => widget.api.startMaintenance(
        tablet.id,
        reason: reason,
        startsOn: startsOn,
        returnOn: returnOn,
      ),
    );
  }

  Widget _dateField({
    required Key key,
    required String label,
    required TextEditingController controller,
  }) => TextField(
    key: key,
    controller: controller,
    enabled: !saving,
    keyboardType: TextInputType.datetime,
    decoration: InputDecoration(
      labelText: label,
      hintText: 'dd/mm/aaaa',
      suffixIcon: IconButton(
        tooltip: 'Escolher no calendário',
        icon: const Icon(Icons.calendar_month_outlined),
        onPressed: saving ? null : () => _pick(controller),
      ),
    ),
  );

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
            // Wrap (e não Row): em telas estreitas ou com fonte grande o texto
            // desce para a linha de baixo em vez de estourar a largura.
            Wrap(
              spacing: AppSpacing.sm,
              runSpacing: AppSpacing.xxs,
              crossAxisAlignment: WrapCrossAlignment.center,
              children: [
                StatusPill(
                  tabletStatusLabel(tablet.status),
                  color: tabletStatusColor(tablet.status),
                ),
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
                      ? 'Você pode corrigir os dados e salvar.'
                      : null,
                ),
              ),
              const SizedBox(height: AppSpacing.sm),
              Row(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Expanded(
                    child: _dateField(
                      key: const Key('maintenance-starts-on'),
                      label: 'Saída para manutenção',
                      controller: startsController,
                    ),
                  ),
                  const SizedBox(width: AppSpacing.sm),
                  Expanded(
                    child: _dateField(
                      key: const Key('maintenance-return-on'),
                      label: 'Devolução prevista',
                      controller: returnController,
                    ),
                  ),
                ],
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
            child: const Text('Confirmar devolução'),
          ),
          FilledButton(
            key: const Key('maintenance-save'),
            onPressed: saving ? null : _start,
            child: const Text('Salvar alterações'),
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
