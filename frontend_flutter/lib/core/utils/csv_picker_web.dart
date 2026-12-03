import 'dart:async';
import 'dart:convert';
import 'dart:js_interop';

import 'package:web/web.dart' as web;

const supportsCsvPicker = true;

Future<({String name, String text})?> pickCsv() async {
  final input = web.HTMLInputElement()
    ..type = 'file'
    ..accept = '.csv,text/csv'
    ..setAttribute('hidden', '');
  final selection = Completer<web.File?>();
  input.addEventListener(
    'change',
    ((web.Event _) {
      if (!selection.isCompleted) selection.complete(input.files?.item(0));
    }).toJS,
  );
  input.addEventListener(
    'cancel',
    ((web.Event _) {
      if (!selection.isCompleted) selection.complete(null);
    }).toJS,
  );
  web.document.body!.appendChild(input);
  try {
    input.click();
    final file = await selection.future;
    if (file == null) return null;
    if (file.size > 256 * 1024) {
      throw const FormatException('O CSV deve ter até 256 KiB.');
    }
    final buffer = await file.arrayBuffer().toDart;
    return (name: file.name, text: utf8.decode(buffer.toDart.asUint8List()));
  } finally {
    input.remove();
  }
}
