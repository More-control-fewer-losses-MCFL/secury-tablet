import 'package:flutter/material.dart';
import 'package:intl/intl.dart';

import '../../core/network/api_exception.dart';
import '../../core/theme/app_theme.dart';
import '../../models/admin_monitoring.dart';
import '../../services/system_api.dart';
import '../../widgets/common_widgets.dart';

class AdminRfidPanel extends StatefulWidget {
  const AdminRfidPanel({required this.api, super.key});

  final SystemApi api;

  @override
  State<AdminRfidPanel> createState() => _AdminRfidPanelState();
}

class _AdminRfidPanelState extends State<AdminRfidPanel> {
  List<RfidReading>? _readings;
  bool _busy = false;
  String? _error;
  String? _result;

  Future<void> _importTablets() async {
    setState(() {
      _busy = true;
      _error = null;
      _result = null;
    });
    try {
      final result = await widget.api.importTablets();
      if (!mounted) return;
      setState(() {
        _result =
            'Tablets: ${result.created} novos · ${result.updated} com etiqueta '
            'trocada · ${result.unchanged} sem mudança';
      });
    } catch (error) {
      if (mounted) {
        setState(() {
          _error = error is ApiException
              ? error.message
              : 'Não foi possível importar os tablets.';
        });
      }
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  Future<void> _update({bool importSheet = false}) async {
    setState(() {
      _busy = true;
      _error = null;
      _result = null;
    });
    try {
      if (importSheet) {
        final result = await widget.api.importRfidReadings();
        if (!mounted) return;
        setState(() {
          _result =
              '${result.imported} importadas · ${result.duplicate} repetidas · '
              '${result.rejected} rejeitadas';
        });
      }
      final readings = await widget.api.adminRfidReadings();
      if (mounted) setState(() => _readings = readings);
    } catch (error) {
      if (mounted) {
        setState(() {
          _error = error is ApiException
              ? error.message
              : 'Não foi possível concluir a operação.';
        });
      }
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    final readings = _readings;
    final dateFormat = DateFormat('dd/MM/yyyy HH:mm:ss');
    return SectionCard(
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          const SectionTitle('Leituras RFID do carrinho'),
          const SizedBox(height: AppSpacing.sm),
          Wrap(
            spacing: AppSpacing.sm,
            runSpacing: AppSpacing.sm,
            children: [
              FilledButton.icon(
                onPressed: _busy ? null : () => _update(importSheet: true),
                icon: const Icon(Icons.download_outlined),
                label: const Text('Importar da planilha'),
              ),
              OutlinedButton.icon(
                onPressed: _busy ? null : _importTablets,
                icon: const Icon(Icons.tablet_mac_outlined),
                label: const Text('Importar tablets da planilha'),
              ),
              OutlinedButton.icon(
                onPressed: _busy ? null : () => _update(),
                icon: const Icon(Icons.refresh),
                label: const Text('Consultar histórico'),
              ),
            ],
          ),
          const SizedBox(height: AppSpacing.sm),
          if (_busy)
            const LinearProgressIndicator(
              semanticsLabel: 'Processando leituras RFID',
            ),
          if (_result case final result?)
            Text(result, semanticsLabel: result),
          if (_error case final error?)
            InlineNotice(title: 'Operação indisponível', message: error),
          if (readings != null)
            if (readings.isEmpty)
              const StateMessage(
                message: 'Nenhuma leitura RFID importada.',
                icon: Icons.nfc_outlined,
              )
            else
              for (final reading in readings)
                ListTile(
                  contentPadding: EdgeInsets.zero,
                  title: Text(reading.uid),
                  subtitle: Text(
                    '${dateFormat.format(reading.occurredAt.toLocal())} · '
                    '${reading.terminal}',
                  ),
                ),
        ],
      ),
    );
  }
}
