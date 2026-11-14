# UI feature parity matrix

**609 static template controls** · **126 PASS** · **2 covered by equivalent** · **0 FAIL** · **481 NOT TESTED**.

See [risk-based workflow evidence](windows/docs/QUIET_PRECISION_RISK_ACCEPTANCE.md). Each JSON control has risk classifications. Equivalent routes receive separate evidence and do not increase direct PASS counts.
Repeated rows share a template. Dynamic choices, shortcuts, conditional branches and status messages remain linked in the JSON reference inventory. An unchanged template alone earns no functional pass. Native Android and Windows display scaling have separate acceptance gates.

| Screen | Control | Original and redesigned source | Status | Actual evidence |
|---|---|---|---|---|
| update | data-copy=${esc(raw)} data-what=${esc(what)} | [windows/static/analysis.js:106](windows/static/analysis.js#L106) | NOT TESTED | NOT TESTED | — |
| update | data-act=all | [windows/static/analysis.js:121](windows/static/analysis.js#L121) | NOT TESTED | NOT TESTED | — |
| update | data-act=delete | [windows/static/analysis.js:122](windows/static/analysis.js#L122) | NOT TESTED | NOT TESTED | — |
| update | data-act=bills | [windows/static/analysis.js:122](windows/static/analysis.js#L122) | PASS | PASS | Edge Bill Book acceptance: date range, printable view, PDF save, combined mode and selected entries. |
| update | data-act=summary | [windows/static/analysis.js:122](windows/static/analysis.js#L122) | NOT TESTED | NOT TESTED | — |
| update | data-act=list | [windows/static/analysis.js:122](windows/static/analysis.js#L122) | NOT TESTED | NOT TESTED | — |
| update | data-act=clear | [windows/static/analysis.js:123](windows/static/analysis.js#L123) | NOT TESTED | NOT TESTED | — |
| openSummary | Close | [windows/static/analysis.js:240](windows/static/analysis.js#L240) | NOT TESTED | NOT TESTED | — |
| openSummary | #smCopy | [windows/static/analysis.js:248](windows/static/analysis.js#L248) | NOT TESTED | NOT TESTED | — |
| paintNav | data-go=${k} | [windows/static/app.js:167](windows/static/app.js#L167) | NOT TESTED | NOT TESTED | — |
| paintNav | data-go=dashboard | [windows/static/app.js:169](windows/static/app.js#L169) | NOT TESTED | NOT TESTED | — |
| paintNav | data-go=registers | [windows/static/app.js:170](windows/static/app.js#L170) | NOT TESTED | NOT TESTED | — |
| paintNav | data-action=add | [windows/static/app.js:171](windows/static/app.js#L171) | NOT TESTED | NOT TESTED | — |
| paintNav | data-go=report | [windows/static/app.js:172](windows/static/app.js#L172) | NOT TESTED | NOT TESTED | — |
| paintNav | data-go=settings | [windows/static/app.js:173](windows/static/app.js#L173) | NOT TESTED | NOT TESTED | — |
| paintNav | data-go=settings data-sec-link=backup | [windows/static/app.js:178](windows/static/app.js#L178) | NOT TESTED | NOT TESTED | — |
| paintNav | data-go=deleted | [windows/static/app.js:179](windows/static/app.js#L179) | NOT TESTED | NOT TESTED | — |
| paintSide | data-ledger=${esc(l.id)} | [windows/static/app.js:184](windows/static/app.js#L184) | NOT TESTED | NOT TESTED | — |
| errorState | data-action=retry | [windows/static/app.js:211](windows/static/app.js#L211) | NOT TESTED | NOT TESTED | — |
| viewDashboard | data-action=export-menu | [windows/static/app.js:231](windows/static/app.js#L231) | NOT TESTED | NOT TESTED | — |
| viewDashboard | data-action=add | [windows/static/app.js:231](windows/static/app.js#L231) | NOT TESTED | NOT TESTED | — |
| viewDashboard | data-go=registers | [windows/static/app.js:256](windows/static/app.js#L256) | NOT TESTED | NOT TESTED | — |
| viewDashboard | data-xlsx=${esc(l.id)} | [windows/static/app.js:261](windows/static/app.js#L261) | NOT TESTED | NOT TESTED | — |
| viewDashboard | data-pdf=${esc(l.id)} | [windows/static/app.js:261](windows/static/app.js#L261) | NOT TESTED | NOT TESTED | — |
| quickAddForm | #qaForm | [windows/static/app.js:309](windows/static/app.js#L309) | NOT TESTED | NOT TESTED | — |
| quickAddForm | #qaLedger | [windows/static/app.js:310](windows/static/app.js#L310) | NOT TESTED | NOT TESTED | — |
| quickAddForm | value=${esc(l.id)} | [windows/static/app.js:310](windows/static/app.js#L310) | NOT TESTED | NOT TESTED | — |
| quickAddForm | #qaDesc | [windows/static/app.js:311](windows/static/app.js#L311) | NOT TESTED | NOT TESTED | — |
| quickAddForm | #qaAmt | [windows/static/app.js:313](windows/static/app.js#L313) | NOT TESTED | NOT TESTED | — |
| quickAddForm | #qaDate | [windows/static/app.js:314](windows/static/app.js#L314) | NOT TESTED | NOT TESTED | — |
| quickAddForm | data-action=qa-more | [windows/static/app.js:317](windows/static/app.js#L317) | NOT TESTED | NOT TESTED | — |
| quickAddForm | ${I.plus} Add | [windows/static/app.js:317](windows/static/app.js#L317) | NOT TESTED | NOT TESTED | — |
| viewRegisters | data-add=${esc(l.id)} | [windows/static/app.js:353](windows/static/app.js#L353) | NOT TESTED | NOT TESTED | — |
| viewRegisters | data-xlsx=${esc(l.id)} | [windows/static/app.js:353](windows/static/app.js#L353) | NOT TESTED | NOT TESTED | — |
| viewRegisters | data-pdf=${esc(l.id)} | [windows/static/app.js:353](windows/static/app.js#L353) | NOT TESTED | NOT TESTED | — |
| viewRegisters | data-action=new-register | [windows/static/app.js:356](windows/static/app.js#L356) | NOT TESTED | NOT TESTED | — |
| viewLedger | data-go=registers | [windows/static/app.js:370](windows/static/app.js#L370) | NOT TESTED | NOT TESTED | — |
| viewLedger | data-xlsx=${esc(l.id)} | [windows/static/app.js:372](windows/static/app.js#L372) | NOT TESTED | NOT TESTED | — |
| viewLedger | data-pdf=${esc(l.id)} | [windows/static/app.js:373](windows/static/app.js#L373) | NOT TESTED | NOT TESTED | — |
| viewLedger | data-action=supporting-documents | [windows/static/app.js:374](windows/static/app.js#L374) | NOT TESTED | NOT TESTED | — |
| viewLedger | data-action=construction-schedule | [windows/static/app.js:375](windows/static/app.js#L375) | NOT TESTED | NOT TESTED | — |
| viewLedger | data-action=ledger-menu | [windows/static/app.js:376](windows/static/app.js#L376) | NOT TESTED | NOT TESTED | — |
| viewLedger | data-action=add | [windows/static/app.js:377](windows/static/app.js#L377) | NOT TESTED | NOT TESTED | — |
| viewLedger | #q | [windows/static/app.js:385](windows/static/app.js#L385) | PASS | PASS | Packaged e2e_quiet_precision: exact amount search, saved rate basis and reachable Save. Save is also exercised by the numeric and discount suites. |
| viewLedger | #from | [windows/static/app.js:386](windows/static/app.js#L386) | NOT TESTED | NOT TESTED | — |
| viewLedger | #to | [windows/static/app.js:386](windows/static/app.js#L386) | NOT TESTED | NOT TESTED | — |
| viewLedger | #added | [windows/static/app.js:387](windows/static/app.js#L387) | NOT TESTED | NOT TESTED | — |
| viewLedger | value=${value} | [windows/static/app.js:387](windows/static/app.js#L387) | NOT TESTED | NOT TESTED | — |
| viewLedger | #entryType | [windows/static/app.js:388](windows/static/app.js#L388) | PASS | PASS | Packaged e2e_kb21 project suite, prior accepted run. |
| viewLedger | value= | [windows/static/app.js:388](windows/static/app.js#L388) | NOT TESTED | NOT TESTED | — |
| viewLedger | value=expense | [windows/static/app.js:388](windows/static/app.js#L388) | NOT TESTED | NOT TESTED | — |
| viewLedger | value=adjustment | [windows/static/app.js:388](windows/static/app.js#L388) | NOT TESTED | NOT TESTED | — |
| viewLedger | #entrySort | [windows/static/app.js:389](windows/static/app.js#L389) | NOT TESTED | NOT TESTED | — |
| viewLedger | #clearDates | [windows/static/app.js:390](windows/static/app.js#L390) | NOT TESTED | NOT TESTED | — |
| viewLedger | #clearF | [windows/static/app.js:391](windows/static/app.js#L391) | PASS | PASS | Packaged e2e_kb21 project suite, prior accepted run. |
| viewLedger | #quick | [windows/static/app.js:394](windows/static/app.js#L394) | NOT TESTED | NOT TESTED | — |
| viewLedger | #qkDate | [windows/static/app.js:396](windows/static/app.js#L396) | NOT TESTED | NOT TESTED | — |
| viewLedger | #qkVch | [windows/static/app.js:397](windows/static/app.js#L397) | NOT TESTED | NOT TESTED | — |
| viewLedger | #qkDesc | [windows/static/app.js:398](windows/static/app.js#L398) | NOT TESTED | NOT TESTED | — |
| viewLedger | #qkCat | [windows/static/app.js:399](windows/static/app.js#L399) | NOT TESTED | NOT TESTED | — |
| viewLedger | #qkQty | [windows/static/app.js:400](windows/static/app.js#L400) | NOT TESTED | NOT TESTED | — |
| viewLedger | #qkRate | [windows/static/app.js:400](windows/static/app.js#L400) | NOT TESTED | NOT TESTED | — |
| viewLedger | #qkAmt | [windows/static/app.js:401](windows/static/app.js#L401) | NOT TESTED | NOT TESTED | — |
| viewLedger | Add entry | [windows/static/app.js:402](windows/static/app.js#L402) | NOT TESTED | NOT TESTED | — |
| paintTable | data-action=show-all | [windows/static/app.js:579](windows/static/app.js#L579) | NOT TESTED | NOT TESTED | — |
| paintTable | data-att=${esc(x.id)} | [windows/static/app.js:585](windows/static/app.js#L585) | NOT TESTED | NOT TESTED | — |
| paintTable | data-preview=${esc(x.id)} | [windows/static/app.js:590](windows/static/app.js#L590) | NOT TESTED | NOT TESTED | — |
| paintTable | data-edit=${esc(x.id)} | [windows/static/app.js:590](windows/static/app.js#L590) | NOT TESTED | NOT TESTED | — |
| paintTable | data-rowmenu=${esc(x.id)} | [windows/static/app.js:590](windows/static/app.js#L590) | NOT TESTED | NOT TESTED | — |
| paintTable | data-action=add | [windows/static/app.js:592](windows/static/app.js#L592) | NOT TESTED | NOT TESTED | — |
| paintTable | data-action=select-all | [windows/static/app.js:597](windows/static/app.js#L597) | NOT TESTED | NOT TESTED | — |
| paintTable | data-edit=${esc(x.id)} data-mid=${esc(x.id)} | [windows/static/app.js:607](windows/static/app.js#L607) | NOT TESTED | NOT TESTED | — |
| paintTable | data-action=m-more | [windows/static/app.js:608](windows/static/app.js#L608) | NOT TESTED | NOT TESTED | — |
| inlineEdit | ${f} | [windows/static/app.js:630](windows/static/app.js#L630) | NOT TESTED | NOT TESTED | — |
| inlineEdit | value=${esc(val)} | [windows/static/app.js:631](windows/static/app.js#L631) | NOT TESTED | NOT TESTED | — |
| openExpense | #exForm | [windows/static/app.js:812](windows/static/app.js#L812) | NOT TESTED | NOT TESTED | — |
| openExpense | #exDraftX | [windows/static/app.js:814](windows/static/app.js#L814) | NOT TESTED | NOT TESTED | — |
| openExpense | #exLedger | [windows/static/app.js:815](windows/static/app.js#L815) | NOT TESTED | NOT TESTED | — |
| openExpense | value=${esc(l.id)} | [windows/static/app.js:815](windows/static/app.js#L815) | NOT TESTED | NOT TESTED | — |
| openExpense | Close | [windows/static/app.js:816](windows/static/app.js#L816) | NOT TESTED | NOT TESTED | — |
| openExpense | #exDesc | [windows/static/app.js:818](windows/static/app.js#L818) | NOT TESTED | NOT TESTED | — |
| openExpense | #exAmt | [windows/static/app.js:819](windows/static/app.js#L819) | NOT TESTED | NOT TESTED | — |
| openExpense | #exDiscountMode | [windows/static/app.js:820](windows/static/app.js#L820) | PASS | PASS | Packaged e2e_kb_features, prior accepted run. |
| openExpense | value= | [windows/static/app.js:820](windows/static/app.js#L820) | NOT TESTED | NOT TESTED | — |
| openExpense | value=fixed | [windows/static/app.js:820](windows/static/app.js#L820) | NOT TESTED | NOT TESTED | — |
| openExpense | value=percent | [windows/static/app.js:820](windows/static/app.js#L820) | NOT TESTED | NOT TESTED | — |
| openExpense | #exDiscountValue | [windows/static/app.js:821](windows/static/app.js#L821) | PASS | PASS | Packaged e2e_kb_features, prior accepted run. |
| openExpense | #exCat | [windows/static/app.js:822](windows/static/app.js#L822) | NOT TESTED | NOT TESTED | — |
| openExpense | #exDate | [windows/static/app.js:823](windows/static/app.js#L823) | NOT TESTED | NOT TESTED | — |
| openExpense | #exVch | [windows/static/app.js:824](windows/static/app.js#L824) | NOT TESTED | NOT TESTED | — |
| openExpense | #exQty | [windows/static/app.js:825](windows/static/app.js#L825) | NOT TESTED | NOT TESTED | — |
| openExpense | #exRate | [windows/static/app.js:826](windows/static/app.js#L826) | NOT TESTED | NOT TESTED | — |
| openExpense | #exBasis | [windows/static/app.js:827](windows/static/app.js#L827) | PASS | PASS | Packaged e2e_quiet_precision: exact amount search, saved rate basis and reachable Save. Save is also exercised by the numeric and discount suites. |
| openExpense | value=1 | [windows/static/app.js:827](windows/static/app.js#L827) | NOT TESTED | NOT TESTED | — |
| openExpense | value=10 | [windows/static/app.js:827](windows/static/app.js#L827) | NOT TESTED | NOT TESTED | — |
| openExpense | value=100 | [windows/static/app.js:827](windows/static/app.js#L827) | NOT TESTED | NOT TESTED | — |
| openExpense | value=1000 | [windows/static/app.js:827](windows/static/app.js#L827) | NOT TESTED | NOT TESTED | — |
| openExpense | data-v=expense | [windows/static/app.js:830](windows/static/app.js#L830) | NOT TESTED | NOT TESTED | — |
| openExpense | data-v=adjustment | [windows/static/app.js:830](windows/static/app.js#L830) | NOT TESTED | NOT TESTED | — |
| openExpense | #exPlotCost | [windows/static/app.js:831](windows/static/app.js#L831) | NOT TESTED | NOT TESTED | — |
| openExpense | #exHistory | [windows/static/app.js:832](windows/static/app.js#L832) | NOT TESTED | NOT TESTED | — |
| openExpense | &lt;summary&gt;Supplier and purchase details (optional) | [windows/static/app.js:833](windows/static/app.js#L833) | NOT TESTED | NOT TESTED | — |
| openExpense | Supplier and purchase details (optional) | [windows/static/app.js:833](windows/static/app.js#L833) | NOT TESTED | NOT TESTED | — |
| openExpense | #exSupplierPick | [windows/static/app.js:834](windows/static/app.js#L834) | NOT TESTED | NOT TESTED | — |
| openExpense | value=${i} | [windows/static/app.js:834](windows/static/app.js#L834) | NOT TESTED | NOT TESTED | — |
| openExpense | #supplier_${key} | [windows/static/app.js:835](windows/static/app.js#L835) | NOT TESTED | NOT TESTED | — |
| openExpense | #exDel | [windows/static/app.js:839](windows/static/app.js#L839) | NOT TESTED | NOT TESTED | — |
| openExpense | #exVoucherLink | [windows/static/app.js:839](windows/static/app.js#L839) | NOT TESTED | NOT TESTED | — |
| openExpense | Cancel | [windows/static/app.js:841](windows/static/app.js#L841) | NOT TESTED | NOT TESTED | — |
| openExpense | #exAgain | [windows/static/app.js:842](windows/static/app.js#L842) | NOT TESTED | NOT TESTED | — |
| openExpense | #exSave | [windows/static/app.js:843](windows/static/app.js#L843) | PASS | PASS | Packaged e2e_quiet_precision: exact amount search, saved rate basis and reachable Save. Save is also exercised by the numeric and discount suites. |
| openExpense | data-vch=${esc(vv)} | [windows/static/app.js:895](windows/static/app.js#L895) | NOT TESTED | NOT TESTED | — |
| reviewDuplicateDialog | &lt;form method="dialog" | [windows/static/app.js:972](windows/static/app.js#L972) | NOT TESTED | NOT TESTED | — |
| reviewDuplicateDialog | &lt;summary&gt;&lt;strong&gt;${batch ? 'Line ' + x.line + ' · ' : ''}${esc(x.description)} | [windows/static/app.js:975](windows/static/app.js#L975) | NOT TESTED | NOT TESTED | — |
| reviewDuplicateDialog | &lt;strong&gt;${batch ? 'Line ' + x.line + ' · ' : ''}${esc(x.description)} | [windows/static/app.js:975](windows/static/app.js#L975) | NOT TESTED | NOT TESTED | — |
| reviewDuplicateDialog | value=cancel | [windows/static/app.js:980](windows/static/app.js#L980) | NOT TESTED | NOT TESTED | — |
| reviewDuplicateDialog | value=save | [windows/static/app.js:980](windows/static/app.js#L980) | NOT TESTED | NOT TESTED | — |
| openRegister | #rgForm | [windows/static/app.js:1030](windows/static/app.js#L1030) | NOT TESTED | NOT TESTED | — |
| openRegister | Close | [windows/static/app.js:1031](windows/static/app.js#L1031) | NOT TESTED | NOT TESTED | — |
| openRegister | data-v=plot | [windows/static/app.js:1033](windows/static/app.js#L1033) | NOT TESTED | NOT TESTED | — |
| openRegister | data-v=general | [windows/static/app.js:1033](windows/static/app.js#L1033) | NOT TESTED | NOT TESTED | — |
| openRegister | #rgName | [windows/static/app.js:1034](windows/static/app.js#L1034) | NOT TESTED | NOT TESTED | — |
| openRegister | #rgAddr | [windows/static/app.js:1035](windows/static/app.js#L1035) | NOT TESTED | NOT TESTED | — |
| openRegister | #rgOpen | [windows/static/app.js:1036](windows/static/app.js#L1036) | NOT TESTED | NOT TESTED | — |
| openRegister | Cancel | [windows/static/app.js:1038](windows/static/app.js#L1038) | NOT TESTED | NOT TESTED | — |
| openRegister | ${edit ? 'Save Changes' : 'Create Register'} | [windows/static/app.js:1038](windows/static/app.js#L1038) | NOT TESTED | NOT TESTED | — |
| viewReport | data-action=new-register | [windows/static/app.js:1099](windows/static/app.js#L1099) | NOT TESTED | NOT TESTED | — |
| viewReport | #rpLedger | [windows/static/app.js:1109](windows/static/app.js#L1109) | NOT TESTED | NOT TESTED | — |
| viewReport | value=${esc(l.id)} | [windows/static/app.js:1109](windows/static/app.js#L1109) | NOT TESTED | NOT TESTED | — |
| viewReport | #rpPeriod | [windows/static/app.js:1110](windows/static/app.js#L1110) | PASS | PASS | Edge Bill Book acceptance: date range, printable view, PDF save, combined mode and selected entries. |
| viewReport | value=${k} | [windows/static/app.js:1110](windows/static/app.js#L1110) | NOT TESTED | NOT TESTED | — |
| viewReport | #rpFrom | [windows/static/app.js:1112](windows/static/app.js#L1112) | PASS | PASS | Edge Bill Book acceptance: date range, printable view, PDF save, combined mode and selected entries. |
| viewReport | #rpTo | [windows/static/app.js:1113](windows/static/app.js#L1113) | PASS | PASS | Edge Bill Book acceptance: date range, printable view, PDF save, combined mode and selected entries. |
| viewReport | #rpOutput | [windows/static/app.js:1114](windows/static/app.js#L1114) | PASS | PASS | Edge Bill Book acceptance: date range, printable view, PDF save, combined mode and selected entries. |
| viewReport | value= | [windows/static/app.js:1114](windows/static/app.js#L1114) | NOT TESTED | NOT TESTED | — |
| viewReport | value=bills | [windows/static/app.js:1114](windows/static/app.js#L1114) | NOT TESTED | NOT TESTED | — |
| viewReport | value=combined | [windows/static/app.js:1114](windows/static/app.js#L1114) | NOT TESTED | NOT TESTED | — |
| viewReport | value=handover | [windows/static/app.js:1114](windows/static/app.js#L1114) | NOT TESTED | NOT TESTED | — |
| viewReport | data-v=full | [windows/static/app.js:1116](windows/static/app.js#L1116) | NOT TESTED | NOT TESTED | — |
| viewReport | data-v=summary | [windows/static/app.js:1116](windows/static/app.js#L1116) | NOT TESTED | NOT TESTED | — |
| viewReport | #rpSum | [windows/static/app.js:1118](windows/static/app.js#L1118) | NOT TESTED | NOT TESTED | — |
| viewReport | #rpVch | [windows/static/app.js:1119](windows/static/app.js#L1119) | NOT TESTED | NOT TESTED | — |
| viewReport | #rpRcpt | [windows/static/app.js:1120](windows/static/app.js#L1120) | NOT TESTED | NOT TESTED | — |
| viewReport | data-go=settings data-sec-link=branding | [windows/static/app.js:1121](windows/static/app.js#L1121) | NOT TESTED | NOT TESTED | — |
| viewReport | #rpNotes | [windows/static/app.js:1122](windows/static/app.js#L1122) | NOT TESTED | NOT TESTED | — |
| viewReport | #rpPdf | [windows/static/app.js:1125](windows/static/app.js#L1125) | PASS | PASS | Edge Bill Book acceptance: date range, printable view, PDF save, combined mode and selected entries. / Packaged filtered export UI saved both files. Independent openpyxl and pypdf readback matched the Rs 144,900 transaction and excluded October rows. |
| viewReport | #rpXlsx | [windows/static/app.js:1126](windows/static/app.js#L1126) | PASS | PASS | Packaged filtered export UI saved both files. Independent openpyxl and pypdf readback matched the Rs 144,900 transaction and excluded October rows. |
| viewReport | #rpOpen | [windows/static/app.js:1126](windows/static/app.js#L1126) | PASS | PASS | Edge Bill Book acceptance: date range, printable view, PDF save, combined mode and selected entries. |
| viewReport | #rpShare | [windows/static/app.js:1127](windows/static/app.js#L1127) | NOT TESTED | NOT TESTED | — |
| exportChoice | data-ex=f | [windows/static/app.js:1216](windows/static/app.js#L1216) | NOT TESTED | NOT TESTED | — |
| exportChoice | data-ex=a | [windows/static/app.js:1217](windows/static/app.js#L1217) | NOT TESTED | NOT TESTED | — |
| openContractorAgreements | Close | [windows/static/app.js:1230](windows/static/app.js#L1230) | NOT TESTED | NOT TESTED | — |
| openContractorAgreements | #contractorForm | [windows/static/app.js:1231](windows/static/app.js#L1231) | NOT TESTED | NOT TESTED | — |
| openContractorAgreements | #contractorPick | [windows/static/app.js:1232](windows/static/app.js#L1232) | NOT TESTED | NOT TESTED | — |
| openContractorAgreements | #contractorName | [windows/static/app.js:1233](windows/static/app.js#L1233) | PASS | PASS | Packaged e2e_kb21 project suite, prior accepted run. |
| openContractorAgreements | #contractorPhase | [windows/static/app.js:1234](windows/static/app.js#L1234) | PASS | PASS | Packaged e2e_kb21 project suite, prior accepted run. |
| openContractorAgreements | &lt;summary&gt;Contractor contact details (optional) | [windows/static/app.js:1235](windows/static/app.js#L1235) | NOT TESTED | NOT TESTED | — |
| openContractorAgreements | Contractor contact details (optional) | [windows/static/app.js:1235](windows/static/app.js#L1235) | NOT TESTED | NOT TESTED | — |
| openContractorAgreements | #contractor_${key} | [windows/static/app.js:1235](windows/static/app.js#L1235) | NOT TESTED | NOT TESTED | — |
| openContractorAgreements | #contractorAgreed | [windows/static/app.js:1236](windows/static/app.js#L1236) | PASS | PASS | Packaged e2e_kb21 project suite, prior accepted run. |
| openContractorAgreements | #contractorDiscountMode | [windows/static/app.js:1237](windows/static/app.js#L1237) | NOT TESTED | NOT TESTED | — |
| openContractorAgreements | value= | [windows/static/app.js:1237](windows/static/app.js#L1237) | NOT TESTED | NOT TESTED | — |
| openContractorAgreements | value=fixed | [windows/static/app.js:1237](windows/static/app.js#L1237) | NOT TESTED | NOT TESTED | — |
| openContractorAgreements | value=percent | [windows/static/app.js:1237](windows/static/app.js#L1237) | NOT TESTED | NOT TESTED | — |
| openContractorAgreements | #contractorDiscountValue | [windows/static/app.js:1238](windows/static/app.js#L1238) | NOT TESTED | NOT TESTED | — |
| openContractorAgreements | #contractorCertified | [windows/static/app.js:1240](windows/static/app.js#L1240) | NOT TESTED | NOT TESTED | — |
| openContractorAgreements | #contractorAdjustment | [windows/static/app.js:1241](windows/static/app.js#L1241) | NOT TESTED | NOT TESTED | — |
| openContractorAgreements | #contractorSearch | [windows/static/app.js:1242](windows/static/app.js#L1242) | PASS | PASS | Packaged e2e_kb21 project suite, prior accepted run. |
| openContractorAgreements | Save agreement | [windows/static/app.js:1243](windows/static/app.js#L1243) | NOT TESTED | NOT TESTED | — |
| paintPayments | data-payment=${esc(row.id)} | [windows/static/app.js:1250](windows/static/app.js#L1250) | NOT TESTED | NOT TESTED | — |
| paintPayments | value= | [windows/static/app.js:1250](windows/static/app.js#L1250) | NOT TESTED | NOT TESTED | — |
| paintPayments | value=payment | [windows/static/app.js:1250](windows/static/app.js#L1250) | NOT TESTED | NOT TESTED | — |
| paintPayments | value=advance | [windows/static/app.js:1250](windows/static/app.js#L1250) | NOT TESTED | NOT TESTED | — |
| paintPicker | value= | [windows/static/app.js:1268](windows/static/app.js#L1268) | NOT TESTED | NOT TESTED | — |
| paintPicker | value=${esc(row.id)} | [windows/static/app.js:1268](windows/static/app.js#L1268) | NOT TESTED | NOT TESTED | — |
| openPlotBudget | Close | [windows/static/app.js:1314](windows/static/app.js#L1314) | NOT TESTED | NOT TESTED | — |
| openPlotBudget | #projectBudgetForm | [windows/static/app.js:1315](windows/static/app.js#L1315) | NOT TESTED | NOT TESTED | — |
| openPlotBudget | #projectBudget | [windows/static/app.js:1315](windows/static/app.js#L1315) | PASS | PASS | Packaged e2e_kb21 project suite, prior accepted run. |
| openPlotBudget | Save project budget | [windows/static/app.js:1315](windows/static/app.js#L1315) | NOT TESTED | NOT TESTED | — |
| openPlotBudget | &lt;summary&gt;Advanced: category budgets and commitments | [windows/static/app.js:1315](windows/static/app.js#L1315) | NOT TESTED | NOT TESTED | — |
| openPlotBudget | Advanced: category budgets and commitments | [windows/static/app.js:1315](windows/static/app.js#L1315) | NOT TESTED | NOT TESTED | — |
| openPlotBudget | #budgetForm | [windows/static/app.js:1316](windows/static/app.js#L1316) | NOT TESTED | NOT TESTED | — |
| openPlotBudget | #budgetPhase | [windows/static/app.js:1317](windows/static/app.js#L1317) | NOT TESTED | NOT TESTED | — |
| openPlotBudget | #budgetAmount | [windows/static/app.js:1318](windows/static/app.js#L1318) | NOT TESTED | NOT TESTED | — |
| openPlotBudget | #budgetRemaining | [windows/static/app.js:1319](windows/static/app.js#L1319) | NOT TESTED | NOT TESTED | — |
| openPlotBudget | Save assumptions | [windows/static/app.js:1320](windows/static/app.js#L1320) | NOT TESTED | NOT TESTED | — |
| openPlotBudget | data-budget-index=${index} | [windows/static/app.js:1328](windows/static/app.js#L1328) | NOT TESTED | NOT TESTED | — |
| openPlotBudget | value=${esc(row.phase)} | [windows/static/app.js:1329](windows/static/app.js#L1329) | NOT TESTED | NOT TESTED | — |
| openNeedsAttention | Close | [windows/static/app.js:1359](windows/static/app.js#L1359) | NOT TESTED | NOT TESTED | — |
| openNeedsAttention | #attentionKind | [windows/static/app.js:1361](windows/static/app.js#L1361) | PASS | PASS | Packaged e2e_kb21 project suite, prior accepted run. |
| openNeedsAttention | value= | [windows/static/app.js:1366](windows/static/app.js#L1366) | NOT TESTED | NOT TESTED | — |
| openNeedsAttention | All checks | [windows/static/app.js:1366](windows/static/app.js#L1366) | NOT TESTED | NOT TESTED | — |
| toast | ${esc(o.action)} | [windows/static/app.js:1452](windows/static/app.js#L1452) | NOT TESTED | NOT TESTED | — |
| openEntryPreview | Close | [windows/static/app.js:1467](windows/static/app.js#L1467) | NOT TESTED | NOT TESTED | — |
| openEntryPreview | #entryPreviewReceipts | [windows/static/app.js:1467](windows/static/app.js#L1467) | NOT TESTED | NOT TESTED | — |
| openEntryPreview | data-m=edit | [windows/static/app.js:1481](windows/static/app.js#L1481) | NOT TESTED | NOT TESTED | — |
| openEntryPreview | data-m=dup | [windows/static/app.js:1481](windows/static/app.js#L1481) | NOT TESTED | NOT TESTED | — |
| openEntryPreview | data-m=att | [windows/static/app.js:1481](windows/static/app.js#L1481) | NOT TESTED | NOT TESTED | — |
| openEntryPreview | data-m=del | [windows/static/app.js:1481](windows/static/app.js#L1481) | NOT TESTED | NOT TESTED | — |
| openEntryPreview | data-x=${esc(l.id)} | [windows/static/app.js:1500](windows/static/app.js#L1500) | NOT TESTED | NOT TESTED | — |
| openEntryPreview | data-p=${esc(l.id)} | [windows/static/app.js:1500](windows/static/app.js#L1500) | NOT TESTED | NOT TESTED | — |
| openEntryPreview | data-m=voucher | [windows/static/app.js:1505](windows/static/app.js#L1505) | NOT TESTED | NOT TESTED | — |
| openEntryPreview | data-m=import | [windows/static/app.js:1505](windows/static/app.js#L1505) | NOT TESTED | NOT TESTED | — |
| openEntryPreview | data-m=x | [windows/static/app.js:1505](windows/static/app.js#L1505) | NOT TESTED | NOT TESTED | — |
| openEntryPreview | data-m=p | [windows/static/app.js:1505](windows/static/app.js#L1505) | NOT TESTED | NOT TESTED | — |
| openEntryPreview | data-m=project-file | [windows/static/app.js:1505](windows/static/app.js#L1505) | NOT TESTED | NOT TESTED | — |
| openEntryPreview | data-m=report | [windows/static/app.js:1505](windows/static/app.js#L1505) | NOT TESTED | NOT TESTED | — |
| openEntryPreview | data-action=summary | [windows/static/app.js:1505](windows/static/app.js#L1505) | NOT TESTED | NOT TESTED | — |
| openEntryPreview | data-m=bills | [windows/static/app.js:1505](windows/static/app.js#L1505) | PASS | PASS | Edge Bill Book acceptance: date range, printable view, PDF save, combined mode and selected entries. |
| openEntryPreview | data-m=rcpt | [windows/static/app.js:1505](windows/static/app.js#L1505) | NOT TESTED | NOT TESTED | — |
| openEntryPreview | data-m=budget | [windows/static/app.js:1505](windows/static/app.js#L1505) | NOT TESTED | NOT TESTED | — |
| openEntryPreview | data-m=contractors | [windows/static/app.js:1505](windows/static/app.js#L1505) | NOT TESTED | NOT TESTED | — |
| openEntryPreview | data-m=attention | [windows/static/app.js:1505](windows/static/app.js#L1505) | NOT TESTED | NOT TESTED | — |
| openEntryPreview | data-m=hist | [windows/static/app.js:1505](windows/static/app.js#L1505) | NOT TESTED | NOT TESTED | — |
| confirmDeleteRegister | Close | [windows/static/app.js:1520](windows/static/app.js#L1520) | NOT TESTED | NOT TESTED | — |
| confirmDeleteRegister | Cancel | [windows/static/app.js:1522](windows/static/app.js#L1522) | NOT TESTED | NOT TESTED | — |
| confirmDeleteRegister | #drGo | [windows/static/app.js:1522](windows/static/app.js#L1522) | NOT TESTED | NOT TESTED | — |
| removeOne | &lt;input type="file" accept="image/*" capture="environment" hidden data-pick | [windows/static/attach.js:81](windows/static/attach.js#L81) | NOT TESTED | NOT TESTED | — |
| removeOne | &lt;input type="file" accept="image/jpeg,image/png,image/webp,application/pdf,.jpg,.jpeg,.png,.webp,.pdf" multiple hidden data-pick | [windows/static/attach.js:82](windows/static/attach.js#L82) | NOT TESTED | NOT TESTED | — |
| removeOne | &lt;span&gt;Compress photos &lt;span class="muted"&gt;— smaller files, receipt stays readable | [windows/static/attach.js:84](windows/static/attach.js#L84) | NOT TESTED | NOT TESTED | — |
| removeOne | Keep | [windows/static/attach.js:99](windows/static/attach.js#L99) | NOT TESTED | NOT TESTED | — |
| removeOne | data-rm-yes=${esc(a.id)} | [windows/static/attach.js:99](windows/static/attach.js#L99) | PASS | PASS | Packaged Windows 2.6.8 gate D: confirmed receipt removal in the viewer; item appeared in Recently Deleted for UI recovery. |
| removeOne | data-view=${key} | [windows/static/attach.js:101](windows/static/attach.js#L101) | PASS | PASS | Packaged Windows 2.6.8 gate D: opened the restored synthetic receipt preview in the redesigned receipt viewer. |
| removeOne | data-drop=${i} | [windows/static/attach.js:103](windows/static/attach.js#L103) | NOT TESTED | NOT TESTED | — |
| removeOne | data-dl=${i} | [windows/static/attach.js:104](windows/static/attach.js#L104) | PASS | PASS | Packaged Windows 2.6.8 gate D: downloaded restored receipt through the redesigned viewer; downloaded SHA-256 matched original. |
| removeOne | data-rm=${i} | [windows/static/attach.js:104](windows/static/attach.js#L104) | PASS | PASS | Packaged Windows 2.6.8 gate D: receipt viewer Remove action led to the confirmation; receipt was then recoverable in Recently Deleted. |
| reload | ${ico.expand}&lt;span&gt;${zoom ? 'Fit' : 'Original'} | [windows/static/attach.js:170](windows/static/attach.js#L170) | NOT TESTED | NOT TESTED | — |
| reload | href=${esc(src)} | [windows/static/attach.js:170](windows/static/attach.js#L170) | NOT TESTED | NOT TESTED | — |
| reload | ${ico.dl}&lt;span&gt;Download | [windows/static/attach.js:171](windows/static/attach.js#L171) | NOT TESTED | NOT TESTED | — |
| reload | &lt;input type="file" accept="image/jpeg,image/png,image/webp,application/pdf,.jpg,.jpeg,.png,.webp,.pdf" hidden data-replace | [windows/static/attach.js:172](windows/static/attach.js#L172) | NOT TESTED | PASS | Packaged release-critical UI: Receipt viewer invalid replacement, successful replacement, Keep and confirmed removal |
| reload | ${ico.trash}&lt;span&gt;Remove | [windows/static/attach.js:173](windows/static/attach.js#L173) | NOT TESTED | PASS | Packaged release-critical UI: Receipt viewer invalid replacement, successful replacement, Keep and confirmed removal |
| reload | Close | [windows/static/attach.js:174](windows/static/attach.js#L174) | NOT TESTED | NOT TESTED | — |
| reload | Previous | [windows/static/attach.js:176](windows/static/attach.js#L176) | NOT TESTED | NOT TESTED | — |
| reload | Next | [windows/static/attach.js:176](windows/static/attach.js#L176) | NOT TESTED | NOT TESTED | — |
| reload | Keep | [windows/static/attach.js:181](windows/static/attach.js#L181) | NOT TESTED | PASS | Packaged release-critical UI: Receipt viewer invalid replacement, successful replacement, Keep and confirmed removal |
| reload | Remove | [windows/static/attach.js:181](windows/static/attach.js#L181) | NOT TESTED | PASS | Packaged release-critical UI: Receipt viewer invalid replacement, successful replacement, Keep and confirmed removal |
| construction_schedule | Close | [windows/static/construction_schedule.js:9](windows/static/construction_schedule.js#L9) | NOT TESTED | NOT TESTED | — |
| construction_schedule | #scNew | [windows/static/construction_schedule.js:10](windows/static/construction_schedule.js#L10) | PASS | PASS | Packaged e2e_kb21 project suite, prior accepted run. |
| construction_schedule | #scMilestone | [windows/static/construction_schedule.js:12](windows/static/construction_schedule.js#L12) | NOT TESTED | NOT TESTED | — |
| construction_schedule | #scTitle | [windows/static/construction_schedule.js:13](windows/static/construction_schedule.js#L13) | PASS | PASS | Packaged e2e_kb21 project suite, prior accepted run. |
| construction_schedule | #scTargetKind | [windows/static/construction_schedule.js:14](windows/static/construction_schedule.js#L14) | PASS | PASS | Packaged e2e_kb21 project suite, prior accepted run. |
| construction_schedule | value=none | [windows/static/construction_schedule.js:14](windows/static/construction_schedule.js#L14) | NOT TESTED | NOT TESTED | — |
| construction_schedule | value=date | [windows/static/construction_schedule.js:14](windows/static/construction_schedule.js#L14) | NOT TESTED | NOT TESTED | — |
| construction_schedule | value=month | [windows/static/construction_schedule.js:14](windows/static/construction_schedule.js#L14) | NOT TESTED | NOT TESTED | — |
| construction_schedule | value=unknown | [windows/static/construction_schedule.js:14](windows/static/construction_schedule.js#L14) | NOT TESTED | NOT TESTED | — |
| construction_schedule | #scTarget | [windows/static/construction_schedule.js:14](windows/static/construction_schedule.js#L14) | PASS | PASS | Packaged e2e_kb21 project suite, prior accepted run. |
| construction_schedule | #scTargetMonth | [windows/static/construction_schedule.js:14](windows/static/construction_schedule.js#L14) | PASS | PASS | Packaged e2e_kb21 project suite, prior accepted run. |
| construction_schedule | #scTargetDay | [windows/static/construction_schedule.js:14](windows/static/construction_schedule.js#L14) | NOT TESTED | NOT TESTED | — |
| construction_schedule | #scTargetMonthNumber | [windows/static/construction_schedule.js:14](windows/static/construction_schedule.js#L14) | NOT TESTED | NOT TESTED | — |
| construction_schedule | value=${String(i+1).padStart(2,'0')} | [windows/static/construction_schedule.js:14](windows/static/construction_schedule.js#L14) | NOT TESTED | NOT TESTED | — |
| construction_schedule | #scStart | [windows/static/construction_schedule.js:15](windows/static/construction_schedule.js#L15) | NOT TESTED | NOT TESTED | — |
| construction_schedule | #scFinish | [windows/static/construction_schedule.js:16](windows/static/construction_schedule.js#L16) | NOT TESTED | NOT TESTED | — |
| construction_schedule | #scStatus | [windows/static/construction_schedule.js:17](windows/static/construction_schedule.js#L17) | NOT TESTED | NOT TESTED | — |
| construction_schedule | Planned | [windows/static/construction_schedule.js:17](windows/static/construction_schedule.js#L17) | NOT TESTED | NOT TESTED | — |
| construction_schedule | #scOrder | [windows/static/construction_schedule.js:18](windows/static/construction_schedule.js#L18) | NOT TESTED | NOT TESTED | — |
| construction_schedule | #scNotes | [windows/static/construction_schedule.js:19](windows/static/construction_schedule.js#L19) | NOT TESTED | NOT TESTED | — |
| construction_schedule | Save milestone | [windows/static/construction_schedule.js:20](windows/static/construction_schedule.js#L20) | NOT TESTED | NOT TESTED | — |
| construction_schedule | #scCancelMilestone | [windows/static/construction_schedule.js:20](windows/static/construction_schedule.js#L20) | NOT TESTED | NOT TESTED | — |
| construction_schedule | #scAddProgress | [windows/static/construction_schedule.js:21](windows/static/construction_schedule.js#L21) | PASS | PASS | Packaged e2e_kb_features, prior accepted run. |
| construction_schedule | #scProgress | [windows/static/construction_schedule.js:22](windows/static/construction_schedule.js#L22) | NOT TESTED | NOT TESTED | — |
| construction_schedule | #scDate | [windows/static/construction_schedule.js:23](windows/static/construction_schedule.js#L23) | PASS | PASS | Packaged e2e_kb_features, prior accepted run. |
| construction_schedule | #scTime | [windows/static/construction_schedule.js:24](windows/static/construction_schedule.js#L24) | NOT TESTED | NOT TESTED | — |
| construction_schedule | #scPercent | [windows/static/construction_schedule.js:25](windows/static/construction_schedule.js#L25) | PASS | PASS | Packaged e2e_kb_features, prior accepted run. |
| construction_schedule | #scDescription | [windows/static/construction_schedule.js:26](windows/static/construction_schedule.js#L26) | PASS | PASS | Packaged e2e_kb_features, prior accepted run. |
| construction_schedule | #scProgressNotes | [windows/static/construction_schedule.js:27](windows/static/construction_schedule.js#L27) | NOT TESTED | NOT TESTED | — |
| construction_schedule | #scPhotos | [windows/static/construction_schedule.js:28](windows/static/construction_schedule.js#L28) | PASS | PASS | Packaged e2e_kb_features, prior accepted run. |
| construction_schedule | #scSaveProgress | [windows/static/construction_schedule.js:29](windows/static/construction_schedule.js#L29) | PASS | PASS | Packaged e2e_kb_features, prior accepted run. |
| construction_schedule | #scCancelProgress | [windows/static/construction_schedule.js:29](windows/static/construction_schedule.js#L29) | NOT TESTED | NOT TESTED | — |
| draw | data-schedule-view=${esc(m.id)} | [windows/static/construction_schedule.js:43](windows/static/construction_schedule.js#L43) | NOT TESTED | NOT TESTED | — |
| draw | data-schedule-edit=${esc(m.id)} | [windows/static/construction_schedule.js:43](windows/static/construction_schedule.js#L43) | NOT TESTED | NOT TESTED | — |
| draw | data-entry-photos=${esc(e.id)} | [windows/static/construction_schedule.js:48](windows/static/construction_schedule.js#L48) | NOT TESTED | NOT TESTED | — |
| draw | data-entry-edit=${esc(e.id)} | [windows/static/construction_schedule.js:48](windows/static/construction_schedule.js#L48) | NOT TESTED | NOT TESTED | — |
| draw | data-entry-history=${esc(e.id)} | [windows/static/construction_schedule.js:48](windows/static/construction_schedule.js#L48) | NOT TESTED | NOT TESTED | — |
| viewSettings | data-sec=${k} | [windows/static/features.js:28](windows/static/features.js#L28) | PASS | PASS | Packaged disposable Settings acceptance navigated all eight tabs. |
| viewSettings | data-v=${v} | [windows/static/features.js:47](windows/static/features.js#L47) | NOT TESTED | NOT TESTED | — |
| viewSettings | data-v=${x} | [windows/static/features.js:49](windows/static/features.js#L49) | NOT TESTED | NOT TESTED | — |
| destCard | Back up to ${esc(d.label)} | [windows/static/features.js:98](windows/static/features.js#L98) | NOT TESTED | NOT TESTED | — |
| destCard | ${d.folder ? 'Change Folder…' : 'Choose Folder…'} | [windows/static/features.js:101](windows/static/features.js#L101) | NOT TESTED | NOT TESTED | Native picker UNVERIFIED. Desktop tools failed to initialize (OS error 3). Prior packaged settings checks simulated the picker response. 2026-11-15 targeted recovery: kernel reset and plain JavaScript both failed before executing with OS error 3. Active console session and standalone packaged 2.6.8 health verified. Native picker remains UNVERIFIED. Exact missing runtime path is unknown. |
| destCard | Open | [windows/static/features.js:101](windows/static/features.js#L101) | NOT TESTED | NOT TESTED | — |
| destCard | data-dcloud=${esc(c.path)} | [windows/static/features.js:102](windows/static/features.js#L102) | NOT TESTED | NOT TESTED | — |
| destCard | Backups to keep | [windows/static/features.js:104](windows/static/features.js#L104) | NOT TESTED | NOT TESTED | — |
| destCard | value=${n} | [windows/static/features.js:104](windows/static/features.js#L104) | NOT TESTED | NOT TESTED | — |
| destCard | Password-protect | [windows/static/features.js:105](windows/static/features.js#L105) | PASS | PASS | Packaged Windows 2.6.8 gate C: enabled password protection and generated an encrypted disposable backup; wrong password refused and correct password unlocked restore. |
| destCard | #bkNow | [windows/static/features.js:121](windows/static/features.js#L121) | PASS | PASS | Packaged disposable Settings acceptance: create and verify backup, Merge, confirmation-gated Replace, Done and byte-for-byte attachment comparisons. |
| destCard | data-v=${k} | [windows/static/features.js:128](windows/static/features.js#L128) | NOT TESTED | NOT TESTED | — |
| destCard | #bkExit | [windows/static/features.js:129](windows/static/features.js#L129) | NOT TESTED | NOT TESTED | — |
| destCard | #bkPw | [windows/static/features.js:132](windows/static/features.js#L132) | PASS | PASS | Packaged Windows 2.6.8 gate C: opened password settings, set a synthetic password and verified persistence; backup password protection was toggled and encrypted backup generated. |
| destCard | #bkPwOff | [windows/static/features.js:132](windows/static/features.js#L132) | NOT TESTED | NOT TESTED | — |
| destCard | #bkTransfer | [windows/static/features.js:134](windows/static/features.js#L134) | NOT TESTED | PASS | Packaged release-critical UI: Encrypted transfer and restore with wrong password, Cancel, Merge and Undo |
| destCard | #bkFile | [windows/static/features.js:135](windows/static/features.js#L135) | NOT TESTED | PASS | Packaged release-critical UI: Encrypted transfer and restore with wrong password, Cancel, Merge and Undo |
| destCard | data-verify-path=${esc(x.path)} | [windows/static/features.js:139](windows/static/features.js#L139) | PASS | PASS | Packaged disposable Settings acceptance: create and verify backup, Merge, confirmation-gated Replace, Done and byte-for-byte attachment comparisons. |
| destCard | data-restore-path=${esc(x.path)} | [windows/static/features.js:139](windows/static/features.js#L139) | PASS | PASS | Packaged disposable Settings acceptance: create and verify backup, Merge, confirmation-gated Replace, Done and byte-for-byte attachment comparisons. |
| askPassword | &lt;div class="sheet-head"&gt;&lt;h2 id="pwT"&gt;Backup Password | [windows/static/features.js:186](windows/static/features.js#L186) | NOT TESTED | NOT TESTED | — |
| askPassword | Close | [windows/static/features.js:186](windows/static/features.js#L186) | NOT TESTED | NOT TESTED | — |
| askPassword | #pw1 | [windows/static/features.js:188](windows/static/features.js#L188) | PASS | PASS | Packaged Windows 2.6.8 gate C: mismatched password fields rejected; matching synthetic password saved and persisted. |
| askPassword | #pw2 | [windows/static/features.js:189](windows/static/features.js#L189) | PASS | PASS | Packaged Windows 2.6.8 gate C: mismatched password fields rejected; matching synthetic password saved and persisted. |
| askPassword | Cancel | [windows/static/features.js:190](windows/static/features.js#L190) | NOT TESTED | NOT TESTED | — |
| askPassword | Save Password | [windows/static/features.js:190](windows/static/features.js#L190) | NOT TESTED | NOT TESTED | — |
| saveTransfer | &lt;div class="sheet-head"&gt;&lt;h2 id="trT"&gt;Save Transfer File | [windows/static/features.js:198](windows/static/features.js#L198) | NOT TESTED | NOT TESTED | — |
| saveTransfer | Close | [windows/static/features.js:198](windows/static/features.js#L198) | NOT TESTED | NOT TESTED | — |
| saveTransfer | #trProt | [windows/static/features.js:200](windows/static/features.js#L200) | NOT TESTED | PASS | Packaged release-critical UI: Encrypted transfer and restore with wrong password, Cancel, Merge and Undo |
| saveTransfer | #trPw | [windows/static/features.js:201](windows/static/features.js#L201) | NOT TESTED | PASS | Packaged release-critical UI: Encrypted transfer and restore with wrong password, Cancel, Merge and Undo |
| saveTransfer | Cancel | [windows/static/features.js:202](windows/static/features.js#L202) | NOT TESTED | NOT TESTED | — |
| saveTransfer | ${I.down} Save to Downloads | [windows/static/features.js:202](windows/static/features.js#L202) | NOT TESTED | NOT TESTED | — |
| unlockBackup | &lt;div class="sheet-head"&gt;&lt;h2 id="ulT"&gt;Password Needed | [windows/static/features.js:222](windows/static/features.js#L222) | NOT TESTED | NOT TESTED | — |
| unlockBackup | Close | [windows/static/features.js:222](windows/static/features.js#L222) | NOT TESTED | NOT TESTED | — |
| unlockBackup | #ulPw | [windows/static/features.js:224](windows/static/features.js#L224) | NOT TESTED | PASS | Packaged release-critical UI: Encrypted transfer and restore with wrong password, Cancel, Merge and Undo |
| unlockBackup | Cancel | [windows/static/features.js:225](windows/static/features.js#L225) | PASS | PASS | Packaged Windows 2.6.8 gate C: cancelled password unlock and verified restore was not applied; wrong password also stayed blocked. |
| unlockBackup | #ulGo | [windows/static/features.js:225](windows/static/features.js#L225) | NOT TESTED | PASS | Packaged release-critical UI: Encrypted transfer and restore with wrong password, Cancel, Merge and Undo |
| openRestoreSheet | &lt;summary&gt;${plural(c.conflict, 'entry was', 'entries were')} changed on both computers — choose which to keep | [windows/static/features.js:243](windows/static/features.js#L243) | NOT TESTED | NOT TESTED | — |
| openRestoreSheet | ${plural(c.conflict, 'entry was', 'entries were')} changed on both computers — choose which to keep | [windows/static/features.js:243](windows/static/features.js#L243) | NOT TESTED | NOT TESTED | — |
| openRestoreSheet | name=cf-${esc(x.id)} value=keep | [windows/static/features.js:245](windows/static/features.js#L245) | NOT TESTED | NOT TESTED | — |
| openRestoreSheet | name=cf-${esc(x.id)} value=theirs | [windows/static/features.js:246](windows/static/features.js#L246) | NOT TESTED | NOT TESTED | — |
| openRestoreSheet | Close | [windows/static/features.js:250](windows/static/features.js#L250) | NOT TESTED | NOT TESTED | — |
| openRestoreSheet | name=rsMode value=merge | [windows/static/features.js:259](windows/static/features.js#L259) | PASS | PASS | Packaged disposable Settings acceptance: create and verify backup, Merge, confirmation-gated Replace, Done and byte-for-byte attachment comparisons. |
| openRestoreSheet | name=rsMode value=replace | [windows/static/features.js:262](windows/static/features.js#L262) | PASS | PASS | Packaged disposable Settings acceptance: create and verify backup, Merge, confirmation-gated Replace, Done and byte-for-byte attachment comparisons. |
| openRestoreSheet | #rsDup | [windows/static/features.js:266](windows/static/features.js#L266) | NOT TESTED | NOT TESTED | — |
| openRestoreSheet | #rsDel | [windows/static/features.js:267](windows/static/features.js#L267) | NOT TESTED | NOT TESTED | — |
| openRestoreSheet | data-v=keep | [windows/static/features.js:268](windows/static/features.js#L268) | NOT TESTED | NOT TESTED | — |
| openRestoreSheet | data-v=theirs | [windows/static/features.js:268](windows/static/features.js#L268) | NOT TESTED | NOT TESTED | — |
| openRestoreSheet | #rsSet | [windows/static/features.js:274](windows/static/features.js#L274) | NOT TESTED | NOT TESTED | — |
| openRestoreSheet | #rsConfirm | [windows/static/features.js:276](windows/static/features.js#L276) | PASS | PASS | Packaged disposable Settings acceptance: create and verify backup, Merge, confirmation-gated Replace, Done and byte-for-byte attachment comparisons. |
| openRestoreSheet | Cancel | [windows/static/features.js:279](windows/static/features.js#L279) | NOT TESTED | NOT TESTED | — |
| openRestoreSheet | #rsGo | [windows/static/features.js:279](windows/static/features.js#L279) | PASS | PASS | Packaged disposable Settings acceptance: create and verify backup, Merge, confirmation-gated Replace, Done and byte-for-byte attachment comparisons. |
| showRestoreDone | #rdUndo | [windows/static/features.js:304](windows/static/features.js#L304) | NOT TESTED | PASS | Packaged release-critical UI: Encrypted transfer and restore with wrong password, Cancel, Merge and Undo |
| showRestoreDone | #rdDone | [windows/static/features.js:304](windows/static/features.js#L304) | PASS | PASS | Packaged disposable Settings acceptance: create and verify backup, Merge, confirmation-gated Replace, Done and byte-for-byte attachment comparisons. |
| showRestoreDone | #phOut | [windows/static/features.js:312](windows/static/features.js#L312) | NOT TESTED | NOT TESTED | — |
| showRestoreDone | #phPass | [windows/static/features.js:317](windows/static/features.js#L317) | NOT TESTED | PASS | e2e_quiet_precision_risk: rejected short passcode on Enter and accepted valid disposable passcode. |
| showRestoreDone | #phOn | [windows/static/features.js:317](windows/static/features.js#L317) | NOT TESTED | PASS | e2e_quiet_precision_risk: enabled phone access via Settings and observed enabled view. |
| showRestoreDone | #phCopy | [windows/static/features.js:323](windows/static/features.js#L323) | NOT TESTED | NOT TESTED | — |
| showRestoreDone | #phPassChg | [windows/static/features.js:323](windows/static/features.js#L323) | NOT TESTED | NOT TESTED | — |
| showRestoreDone | #phOff | [windows/static/features.js:323](windows/static/features.js#L323) | NOT TESTED | PASS | e2e_quiet_precision_risk: disabled access and verified pairing entry point absent. |
| showRestoreDone | #phTest | [windows/static/features.js:324](windows/static/features.js#L324) | NOT TESTED | NOT TESTED | — |
| showRestoreDone | &lt;summary&gt;Phone can’t connect? | [windows/static/features.js:325](windows/static/features.js#L325) | NOT TESTED | NOT TESTED | — |
| showRestoreDone | Phone can’t connect? | [windows/static/features.js:325](windows/static/features.js#L325) | NOT TESTED | NOT TESTED | — |
| showRestoreDone | data-revoke=${esc(x.id)} | [windows/static/features.js:331](windows/static/features.js#L331) | NOT TESTED | NOT TESTED | — |
| showRestoreDone | data-syedit=${esc(d.id)} data-allowed=${!d.edit_register_entries} | [windows/static/features.js:333](windows/static/features.js#L333) | PASS | PASS | Packaged Windows 2.6.8 gate A: paired disposable client was granted permission in Settings, authorized KB-22 edit accepted, permission revoked in UI, and a subsequent unauthorized edit rejected without changing totals. |
| showRestoreDone | data-syrevoke=${esc(d.id)} | [windows/static/features.js:333](windows/static/features.js#L333) | PASS | PASS | Packaged Windows 2.6.8 gate A: revoke action used from Settings; client permission state changed to false and subsequent edit was denied. |
| showRestoreDone | #syPair | [windows/static/features.js:333](windows/static/features.js#L333) | PASS | PASS | Packaged Windows 2.6.8 gate A: Pair Phone UI opened and its pairing data was used by an encrypted disposable-client simulation; no physical phone or camera scan was used. |
| showRestoreDone | &lt;div class="sheet-head"&gt;&lt;h2 id="pcT"&gt;Change Passcode | [windows/static/features.js:343](windows/static/features.js#L343) | NOT TESTED | NOT TESTED | — |
| showRestoreDone | Close | [windows/static/features.js:343](windows/static/features.js#L343) | NOT TESTED | NOT TESTED | — |
| showRestoreDone | #pcNew | [windows/static/features.js:344](windows/static/features.js#L344) | NOT TESTED | NOT TESTED | — |
| showRestoreDone | Cancel | [windows/static/features.js:345](windows/static/features.js#L345) | NOT TESTED | NOT TESTED | — |
| showRestoreDone | Change | [windows/static/features.js:345](windows/static/features.js#L345) | NOT TESTED | NOT TESTED | — |
| showRestoreDone | #syReject | [windows/static/features.js:360](windows/static/features.js#L360) | NOT TESTED | NOT TESTED | — |
| showRestoreDone | #syApprove | [windows/static/features.js:360](windows/static/features.js#L360) | NOT TESTED | NOT TESTED | — |
| showRestoreDone | #syUsePin | [windows/static/features.js:362](windows/static/features.js#L362) | NOT TESTED | NOT TESTED | — |
| poll | #brForm | [windows/static/features.js:415](windows/static/features.js#L415) | NOT TESTED | PASS | e2e_quiet_precision_risk: Save returned success and persisted branding. |
| poll | #brName | [windows/static/features.js:417](windows/static/features.js#L417) | NOT TESTED | PASS | e2e_quiet_precision_risk: saved header name and checked it after reload. |
| poll | #brDetails | [windows/static/features.js:418](windows/static/features.js#L418) | NOT TESTED | NOT TESTED | — |
| poll | #brPrep | [windows/static/features.js:419](windows/static/features.js#L419) | NOT TESTED | NOT TESTED | — |
| poll | #brAppr | [windows/static/features.js:420](windows/static/features.js#L420) | NOT TESTED | NOT TESTED | — |
| poll | #brHead | [windows/static/features.js:421](windows/static/features.js#L421) | NOT TESTED | NOT TESTED | — |
| poll | #brFoot | [windows/static/features.js:422](windows/static/features.js#L422) | NOT TESTED | NOT TESTED | — |
| poll | #brLogo | [windows/static/features.js:424](windows/static/features.js#L424) | NOT TESTED | PASS | Packaged release-critical UI: Report logo upload, reload and removal |
| poll | #brNoLogo | [windows/static/features.js:424](windows/static/features.js#L424) | NOT TESTED | PASS | Packaged release-critical UI: Report logo upload, reload and removal |
| poll | #brSig | [windows/static/features.js:425](windows/static/features.js#L425) | NOT TESTED | PASS | e2e_quiet_precision_risk: disabled signature lines and verified persistence. |
| poll | data-go=report | [windows/static/features.js:426](windows/static/features.js#L426) | NOT TESTED | NOT TESTED | — |
| poll | Save | [windows/static/features.js:426](windows/static/features.js#L426) | NOT TESTED | NOT TESTED | — |
| poll | #dtImport | [windows/static/features.js:445](windows/static/features.js#L445) | NOT TESTED | NOT TESTED | — |
| poll | data-go-sec=backup | [windows/static/features.js:446](windows/static/features.js#L446) | NOT TESTED | NOT TESTED | — |
| poll | data-go=deleted | [windows/static/features.js:447](windows/static/features.js#L447) | NOT TESTED | NOT TESTED | — |
| poll | data-go=history | [windows/static/features.js:448](windows/static/features.js#L448) | NOT TESTED | NOT TESTED | — |
| poll | #dtRmSample | [windows/static/features.js:449](windows/static/features.js#L449) | NOT TESTED | NOT TESTED | — |
| poll | #dtSample | [windows/static/features.js:449](windows/static/features.js#L449) | NOT TESTED | NOT TESTED | — |
| poll | #dtAttCheck | [windows/static/features.js:450](windows/static/features.js#L450) | NOT TESTED | NOT TESTED | — |
| poll | #dtShow | [windows/static/features.js:452](windows/static/features.js#L452) | NOT TESTED | NOT TESTED | — |
| poll | #dtAttForget | [windows/static/features.js:467](windows/static/features.js#L467) | NOT TESTED | NOT TESTED | — |
| poll | data-go-sec=updates | [windows/static/features.js:482](windows/static/features.js#L482) | NOT TESTED | NOT TESTED | — |
| poll | data-restore-path=${esc(u.pre_update_backups[0].path)} | [windows/static/features.js:483](windows/static/features.js#L483) | NOT TESTED | COVERED BY EQUIVALENT | Same path-based restore dialog exercised by packaged e2e_quiet_precision_remaining in Backup Settings. Actual pre-update recovery button not clicked. |
| poll | Move ${esc(c.name)} up | [windows/static/features.js:498](windows/static/features.js#L498) | NOT TESTED | PASS | Packaged release-critical UI: Category rename cancel/save and move up |
| poll | Move ${esc(c.name)} down | [windows/static/features.js:498](windows/static/features.js#L498) | NOT TESTED | NOT TESTED | — |
| poll | ${esc(c.name)}${c.active ? '' : ' &lt;span class="tag xs"&gt;Off | [windows/static/features.js:499](windows/static/features.js#L499) | NOT TESTED | PASS | Packaged release-critical UI: Category rename cancel/save and move up |
| poll | ${I.plus} Sub | [windows/static/features.js:501](windows/static/features.js#L501) | NOT TESTED | NOT TESTED | — |
| poll | ${esc(c.name)} available for new entries | [windows/static/features.js:502](windows/static/features.js#L502) | NOT TESTED | NOT TESTED | — |
| poll | Remove ${esc(c.name)} | [windows/static/features.js:503](windows/static/features.js#L503) | NOT TESTED | NOT TESTED | — |
| poll | data-v=plot | [windows/static/features.js:505](windows/static/features.js#L505) | NOT TESTED | NOT TESTED | — |
| poll | data-v=general | [windows/static/features.js:505](windows/static/features.js#L505) | NOT TESTED | NOT TESTED | — |
| poll | #ctAdd | [windows/static/features.js:507](windows/static/features.js#L507) | NOT TESTED | PASS | e2e_quiet_precision_risk: created an unused General category. |
| poll | #ctName | [windows/static/features.js:507](windows/static/features.js#L507) | NOT TESTED | PASS | e2e_quiet_precision_risk: entered a category name and verified the resulting row. |
| poll | ${I.plus} Add | [windows/static/features.js:507](windows/static/features.js#L507) | NOT TESTED | NOT TESTED | — |
| poll | #ctFixed | [windows/static/features.js:510](windows/static/features.js#L510) | NOT TESTED | NOT TESTED | — |
| nameSheet | &lt;div class="sheet-head"&gt;&lt;h2 id="nmT"&gt;${esc(title)} | [windows/static/features.js:536](windows/static/features.js#L536) | NOT TESTED | NOT TESTED | — |
| nameSheet | Close | [windows/static/features.js:536](windows/static/features.js#L536) | NOT TESTED | NOT TESTED | — |
| nameSheet | #nmIn | [windows/static/features.js:537](windows/static/features.js#L537) | NOT TESTED | NOT TESTED | — |
| nameSheet | #nmUpd | [windows/static/features.js:538](windows/static/features.js#L538) | NOT TESTED | NOT TESTED | — |
| nameSheet | Cancel | [windows/static/features.js:539](windows/static/features.js#L539) | NOT TESTED | NOT TESTED | — |
| nameSheet | Save | [windows/static/features.js:539](windows/static/features.js#L539) | NOT TESTED | NOT TESTED | — |
| nameSheet | #upDl | [windows/static/features.js:552](windows/static/features.js#L552) | PASS | PASS | Packaged Windows 2.6.7-labeled disposable candidate: downloaded signed publisher installer; size and SHA-256 matched signed release metadata. |
| nameSheet | #upInstall | [windows/static/features.js:554](windows/static/features.js#L554) | PASS | PASS | Packaged Windows 2.6.7-labeled disposable candidate: opened install confirmation from the ready state, chose Not Now, verified no install request and no installer execution. |
| nameSheet | #upCheck2 | [windows/static/features.js:555](windows/static/features.js#L555) | NOT TESTED | NOT TESTED | — |
| nameSheet | data-v=stable | [windows/static/features.js:561](windows/static/features.js#L561) | NOT TESTED | NOT TESTED | — |
| nameSheet | data-v=beta | [windows/static/features.js:561](windows/static/features.js#L561) | NOT TESTED | NOT TESTED | — |
| nameSheet | #upFolder | [windows/static/features.js:562](windows/static/features.js#L562) | NOT TESTED | NOT TESTED | — |
| nameSheet | #upUrl | [windows/static/features.js:562](windows/static/features.js#L562) | NOT TESTED | PASS | e2e_quiet_precision_risk: opened feed editing, pressed Escape and verified Check remained disabled. Feed save is pending. |
| nameSheet | #upAuto | [windows/static/features.js:563](windows/static/features.js#L563) | NOT TESTED | PASS | e2e_quiet_precision_risk: turned automatic update checks off and verified after reload. |
| nameSheet | #upCheck | [windows/static/features.js:564](windows/static/features.js#L564) | PASS | PASS | Packaged Windows 2.6.7-labeled disposable candidate: saved HTTPS release feed; Check showed authentic signed Windows 2.6.8. Invalid/inaccessible feed showed an error. Actual 2.6.8 package returned up-to-date. |
| nameSheet | #abRollback | [windows/static/features.js:566](windows/static/features.js#L566) | NOT TESTED | NOT TESTED | — |
| nameSheet | Not Now | [windows/static/features.js:584](windows/static/features.js#L584) | PASS | PASS | Packaged Windows 2.6.7-labeled disposable candidate: cancelled the ready-to-install confirmation; app stayed open and no installer was launched. |
| nameSheet | #inGo | [windows/static/features.js:584](windows/static/features.js#L584) | NOT TESTED | NOT TESTED | — |
| nameSheet | #rbGo | [windows/static/features.js:593](windows/static/features.js#L593) | NOT TESTED | NOT TESTED | — |
| removeSamples | Close | [windows/static/features.js:601](windows/static/features.js#L601) | NOT TESTED | NOT TESTED | — |
| removeSamples | Cancel | [windows/static/features.js:603](windows/static/features.js#L603) | NOT TESTED | NOT TESTED | — |
| removeSamples | #smGo | [windows/static/features.js:603](windows/static/features.js#L603) | NOT TESTED | NOT TESTED | — |
| removeSamples | data-action=new-register | [windows/static/features.js:617](windows/static/features.js#L617) | NOT TESTED | NOT TESTED | — |
| removeSamples | data-action=import-excel | [windows/static/features.js:618](windows/static/features.js#L618) | NOT TESTED | NOT TESTED | — |
| removeSamples | #wcFile | [windows/static/features.js:619](windows/static/features.js#L619) | NOT TESTED | NOT TESTED | — |
| removeSamples | data-action=load-sample | [windows/static/features.js:621](windows/static/features.js#L621) | NOT TESTED | NOT TESTED | — |
| removeSamples | data-action=keep-samples | [windows/static/features.js:627](windows/static/features.js#L627) | NOT TESTED | NOT TESTED | — |
| removeSamples | data-action=remove-samples | [windows/static/features.js:627](windows/static/features.js#L627) | NOT TESTED | NOT TESTED | — |
| removeSamples | data-restore-path=${esc(x.path)} | [windows/static/features.js:634](windows/static/features.js#L634) | PASS | COVERED BY EQUIVALENT | Packaged disposable Settings acceptance: create and verify backup, Merge, confirmation-gated Replace, Done and byte-for-byte attachment comparisons. / Same startRestore({path}) dialog exercised by packaged e2e_quiet_precision_remaining in Backup Settings (Merge and Replace). Recovery screen route itself was not opened. |
| removeSamples | #rcFile | [windows/static/features.js:635](windows/static/features.js#L635) | NOT TESTED | NOT TESTED | — |
| viewHistory | data-ledger=${esc(L.id)} | [windows/static/features.js:648](windows/static/features.js#L648) | NOT TESTED | NOT TESTED | — |
| viewHistory | data-go=deleted | [windows/static/features.js:649](windows/static/features.js#L649) | NOT TESTED | NOT TESTED | — |
| historyList | data-hist=${h.id} data-kind=${h.action} data-batch=${esc(h.batch)} data-entity=${h.entity} | [windows/static/features.js:660](windows/static/features.js#L660) | NOT TESTED | NOT TESTED | — |
| viewDeleted | data-go=history | [windows/static/features.js:680](windows/static/features.js#L680) | NOT TESTED | NOT TESTED | — |
| viewDeleted | data-hist=${x.id} data-kind=delete | [windows/static/features.js:684](windows/static/features.js#L684) | PASS | PASS | Packaged Windows 2.6.8 gate D: restored the deleted receipt through Recently Deleted; original attachment ID, expense association, voucher, timestamp, totals and SHA-256 matched. |
| openVoucher | #vcForm | [windows/static/features.js:699](windows/static/features.js#L699) | NOT TESTED | NOT TESTED | — |
| openVoucher | #vcLedger | [windows/static/features.js:700](windows/static/features.js#L700) | NOT TESTED | NOT TESTED | — |
| openVoucher | value=${esc(l.id)} | [windows/static/features.js:700](windows/static/features.js#L700) | NOT TESTED | NOT TESTED | — |
| openVoucher | Close | [windows/static/features.js:701](windows/static/features.js#L701) | NOT TESTED | NOT TESTED | — |
| openVoucher | #vcDate | [windows/static/features.js:703](windows/static/features.js#L703) | NOT TESTED | NOT TESTED | — |
| openVoucher | #vcNo | [windows/static/features.js:704](windows/static/features.js#L704) | NOT TESTED | NOT TESTED | — |
| openVoucher | value=1 | [windows/static/features.js:705](windows/static/features.js#L705) | NOT TESTED | NOT TESTED | — |
| openVoucher | value=10 | [windows/static/features.js:705](windows/static/features.js#L705) | NOT TESTED | NOT TESTED | — |
| openVoucher | value=100 | [windows/static/features.js:705](windows/static/features.js#L705) | NOT TESTED | NOT TESTED | — |
| openVoucher | value=1000 | [windows/static/features.js:705](windows/static/features.js#L705) | NOT TESTED | NOT TESTED | — |
| openVoucher | #vcAdd | [windows/static/features.js:706](windows/static/features.js#L706) | PASS | PASS | Edge numeric integrity acceptance: multiline validation and whole-batch save. |
| openVoucher | Cancel | [windows/static/features.js:710](windows/static/features.js#L710) | NOT TESTED | NOT TESTED | — |
| openVoucher | #vcSave | [windows/static/features.js:710](windows/static/features.js#L710) | PASS | PASS | Edge numeric integrity acceptance: multiline validation and whole-batch save. |
| openVoucher | Description | [windows/static/features.js:717](windows/static/features.js#L717) | NOT TESTED | NOT TESTED | — |
| openVoucher | Category | [windows/static/features.js:717](windows/static/features.js#L717) | NOT TESTED | NOT TESTED | — |
| openVoucher | value=1 | [windows/static/features.js:717](windows/static/features.js#L717) | NOT TESTED | NOT TESTED | — |
| openVoucher | Rate | [windows/static/features.js:717](windows/static/features.js#L717) | NOT TESTED | NOT TESTED | — |
| openVoucher | Amount | [windows/static/features.js:717](windows/static/features.js#L717) | NOT TESTED | NOT TESTED | — |
| openVoucher | Remove line | [windows/static/features.js:717](windows/static/features.js#L717) | NOT TESTED | NOT TESTED | — |
| openVoucher | Rate basis | [windows/static/features.js:719](windows/static/features.js#L719) | NOT TESTED | NOT TESTED | — |
| openImport | Close | [windows/static/features.js:782](windows/static/features.js#L782) | NOT TESTED | NOT TESTED | — |
| openImport | #imFile | [windows/static/features.js:784](windows/static/features.js#L784) | PASS | PASS | Edge Excel import and bulk deletion acceptance: preview, reject unsafe selections, commit, confirm and History undo. |
| openImport | Cancel | [windows/static/features.js:786](windows/static/features.js#L786) | NOT TESTED | NOT TESTED | — |
| openImport | #imFile2 | [windows/static/features.js:791](windows/static/features.js#L791) | NOT TESTED | NOT TESTED | — |
| importStep2 | #imTarget | [windows/static/features.js:810](windows/static/features.js#L810) | NOT TESTED | NOT TESTED | — |
| importStep2 | value=__new | [windows/static/features.js:810](windows/static/features.js#L810) | NOT TESTED | NOT TESTED | — |
| importStep2 | value=${esc(l.id)} | [windows/static/features.js:810](windows/static/features.js#L810) | NOT TESTED | NOT TESTED | — |
| importStep2 | #imName | [windows/static/features.js:811](windows/static/features.js#L811) | NOT TESTED | NOT TESTED | — |
| importStep2 | #imType | [windows/static/features.js:812](windows/static/features.js#L812) | NOT TESTED | NOT TESTED | — |
| importStep2 | value=plot | [windows/static/features.js:812](windows/static/features.js#L812) | NOT TESTED | NOT TESTED | — |
| importStep2 | value=general | [windows/static/features.js:812](windows/static/features.js#L812) | NOT TESTED | NOT TESTED | — |
| importStep2 | #imOpen | [windows/static/features.js:813](windows/static/features.js#L813) | NOT TESTED | NOT TESTED | — |
| importStep2 | #imSheet | [windows/static/features.js:814](windows/static/features.js#L814) | NOT TESTED | NOT TESTED | — |
| importStep2 | ${esc(v)} | [windows/static/features.js:814](windows/static/features.js#L814) | NOT TESTED | NOT TESTED | — |
| importStep2 | #imDateOrder | [windows/static/features.js:815](windows/static/features.js#L815) | NOT TESTED | NOT TESTED | — |
| importStep2 | value=auto | [windows/static/features.js:815](windows/static/features.js#L815) | NOT TESTED | NOT TESTED | — |
| importStep2 | value=dmy | [windows/static/features.js:815](windows/static/features.js#L815) | NOT TESTED | NOT TESTED | — |
| importStep2 | value=mdy | [windows/static/features.js:815](windows/static/features.js#L815) | NOT TESTED | NOT TESTED | — |
| importStep2 | #imCarry | [windows/static/features.js:816](windows/static/features.js#L816) | NOT TESTED | NOT TESTED | — |
| importStep2 | &lt;summary&gt;Columns — change if needed | [windows/static/features.js:819](windows/static/features.js#L819) | NOT TESTED | NOT TESTED | — |
| importStep2 | Columns — change if needed | [windows/static/features.js:819](windows/static/features.js#L819) | NOT TESTED | NOT TESTED | — |
| importStep2 | data-map=${f} | [windows/static/features.js:819](windows/static/features.js#L819) | NOT TESTED | NOT TESTED | — |
| importStep2 | value= | [windows/static/features.js:819](windows/static/features.js#L819) | NOT TESTED | NOT TESTED | — |
| importStep2 | value=${i} | [windows/static/features.js:819](windows/static/features.js#L819) | NOT TESTED | NOT TESTED | — |
| importStep2 | data-v=${v} | [windows/static/features.js:820](windows/static/features.js#L820) | NOT TESTED | NOT TESTED | — |
| importStep2 | #imAll | [windows/static/features.js:821](windows/static/features.js#L821) | NOT TESTED | NOT TESTED | — |
| importStep2 | #imMore | [windows/static/features.js:822](windows/static/features.js#L822) | NOT TESTED | NOT TESTED | — |
| importStep2 | #imReviewed | [windows/static/features.js:823](windows/static/features.js#L823) | NOT TESTED | NOT TESTED | — |
| importStep2 | Cancel | [windows/static/features.js:826](windows/static/features.js#L826) | NOT TESTED | NOT TESTED | — |
| importStep2 | #imGo | [windows/static/features.js:826](windows/static/features.js#L826) | PASS | PASS | Edge Excel import and bulk deletion acceptance: preview, reject unsafe selections, commit, confirm and History undo. |
| importStep2 | data-row=${i.row} | [windows/static/features.js:830](windows/static/features.js#L830) | NOT TESTED | NOT TESTED | — |
| importStep2 | &lt;summary&gt;Compare ${i.candidates.length} existing candidate(s) | [windows/static/features.js:830](windows/static/features.js#L830) | NOT TESTED | NOT TESTED | — |
| importStep2 | Compare ${i.candidates.length} existing candidate(s) | [windows/static/features.js:830](windows/static/features.js#L830) | NOT TESTED | NOT TESTED | — |
| refresh | Close | [windows/static/features.js:875](windows/static/features.js#L875) | NOT TESTED | NOT TESTED | — |
| refresh | #bdConfirm | [windows/static/features.js:875](windows/static/features.js#L875) | PASS | PASS | Edge Excel import and bulk deletion acceptance: preview, reject unsafe selections, commit, confirm and History undo. |
| refresh | Cancel | [windows/static/features.js:875](windows/static/features.js#L875) | NOT TESTED | NOT TESTED | — |
| refresh | #bdGo | [windows/static/features.js:875](windows/static/features.js#L875) | PASS | PASS | Edge Excel import and bulk deletion acceptance: preview, reject unsafe selections, commit, confirm and History undo. |
| index | data-action=new-register | [windows/static/index.html:23](windows/static/index.html#L23) | NOT TESTED | NOT TESTED | — |
| login | #f | [windows/static/login.html:25](windows/static/login.html#L25) | NOT TESTED | NOT TESTED | — |
| login | #p | [windows/static/login.html:26](windows/static/login.html#L26) | NOT TESTED | NOT TESTED | — |
| login | #d | [windows/static/login.html:27](windows/static/login.html#L27) | NOT TESTED | NOT TESTED | — |
| login | #b | [windows/static/login.html:29](windows/static/login.html#L29) | NOT TESTED | NOT TESTED | — |
| project_file | Close | [windows/static/project_file.js:7](windows/static/project_file.js#L7) | NOT TESTED | NOT TESTED | — |
| project_file | #pfSearch | [windows/static/project_file.js:8](windows/static/project_file.js#L8) | PASS | PASS | Edge Project File acceptance: synthetic upload, receipt reuse, link, filter, handover, removal and byte deduplication. |
| project_file | #pfBills | [windows/static/project_file.js:9](windows/static/project_file.js#L9) | NOT TESTED | NOT TESTED | — |
| project_file | #pfBillCount | [windows/static/project_file.js:9](windows/static/project_file.js#L9) | PASS | PASS | Packaged e2e_kb21 project suite, prior accepted run. |
| project_file | #pfAllDocs | [windows/static/project_file.js:11](windows/static/project_file.js#L11) | PASS | PASS | Edge Project File acceptance: synthetic upload, receipt reuse, link, filter, handover, removal and byte deduplication. |
| project_file | #pfMore | [windows/static/project_file.js:11](windows/static/project_file.js#L11) | NOT TESTED | NOT TESTED | — |
| project_file | #pfForm | [windows/static/project_file.js:12](windows/static/project_file.js#L12) | NOT TESTED | NOT TESTED | — |
| project_file | #pfFormTitle | [windows/static/project_file.js:12](windows/static/project_file.js#L12) | NOT TESTED | NOT TESTED | — |
| project_file | #pfDocTitle | [windows/static/project_file.js:12](windows/static/project_file.js#L12) | PASS | PASS | Edge Project File acceptance: synthetic upload, receipt reuse, link, filter, handover, removal and byte deduplication. |
| project_file | #pfKind | [windows/static/project_file.js:12](windows/static/project_file.js#L12) | PASS | PASS | Edge Project File acceptance: synthetic upload, receipt reuse, link, filter, handover, removal and byte deduplication. |
| project_file | value=${v} | [windows/static/project_file.js:12](windows/static/project_file.js#L12) | NOT TESTED | NOT TESTED | — |
| project_file | #pfPaper | [windows/static/project_file.js:12](windows/static/project_file.js#L12) | PASS | PASS | Edge Project File acceptance: synthetic upload, receipt reuse, link, filter, handover, removal and byte deduplication. |
| project_file | #pfLink | [windows/static/project_file.js:13](windows/static/project_file.js#L13) | PASS | PASS | Edge Project File acceptance: synthetic upload, receipt reuse, link, filter, handover, removal and byte deduplication. |
| project_file | value= | [windows/static/project_file.js:13](windows/static/project_file.js#L13) | NOT TESTED | NOT TESTED | — |
| project_file | value=${esc(x.id)} | [windows/static/project_file.js:13](windows/static/project_file.js#L13) | NOT TESTED | NOT TESTED | — |
| project_file | #pfSource | [windows/static/project_file.js:14](windows/static/project_file.js#L14) | PASS | PASS | Edge Project File acceptance: synthetic upload, receipt reuse, link, filter, handover, removal and byte deduplication. |
| project_file | value=upload | [windows/static/project_file.js:14](windows/static/project_file.js#L14) | NOT TESTED | NOT TESTED | — |
| project_file | value=receipt | [windows/static/project_file.js:14](windows/static/project_file.js#L14) | NOT TESTED | NOT TESTED | — |
| project_file | #pfUpload | [windows/static/project_file.js:15](windows/static/project_file.js#L15) | PASS | PASS | Edge Project File acceptance: synthetic upload, receipt reuse, link, filter, handover, removal and byte deduplication. |
| project_file | #pfTakePhoto | [windows/static/project_file.js:15](windows/static/project_file.js#L15) | NOT TESTED | NOT TESTED | — |
| project_file | #pfCamera | [windows/static/project_file.js:15](windows/static/project_file.js#L15) | NOT TESTED | NOT TESTED | — |
| project_file | #pfReceipt | [windows/static/project_file.js:16](windows/static/project_file.js#L16) | PASS | PASS | Edge Project File acceptance: synthetic upload, receipt reuse, link, filter, handover, removal and byte deduplication. |
| project_file | #pfSave | [windows/static/project_file.js:17](windows/static/project_file.js#L17) | PASS | PASS | Edge Project File acceptance: synthetic upload, receipt reuse, link, filter, handover, removal and byte deduplication. |
| project_file | #pfCancelEdit | [windows/static/project_file.js:17](windows/static/project_file.js#L17) | NOT TESTED | NOT TESTED | — |
| project_file | #pfPrintBills | [windows/static/project_file.js:19](windows/static/project_file.js#L19) | NOT TESTED | NOT TESTED | — |
| project_file | #pfHandover | [windows/static/project_file.js:19](windows/static/project_file.js#L19) | PASS | PASS | Edge Project File acceptance: synthetic upload, receipt reuse, link, filter, handover, removal and byte deduplication. |
| draw | data-pf-bill=${esc(b.id)} | [windows/static/project_file.js:27](windows/static/project_file.js#L27) | NOT TESTED | NOT TESTED | — |
| draw | data-pf-select=${esc(d.id)} | [windows/static/project_file.js:28](windows/static/project_file.js#L28) | NOT TESTED | PASS | Final e2e_project_file: selected a document and checked its inclusion and excluded document count in the handover PDF. |
| draw | data-pf-view=${esc(d.id)} | [windows/static/project_file.js:28](windows/static/project_file.js#L28) | NOT TESTED | PASS | Final e2e_project_file: opened original document viewer on desktop and authenticated LAN browser. |
| draw | data-pf-edit=${esc(d.id)} | [windows/static/project_file.js:28](windows/static/project_file.js#L28) | NOT TESTED | PASS | Final e2e_project_file: edited a document link and verified the saved voucher association. |
| draw | data-pf-remove=${esc(d.id)} | [windows/static/project_file.js:28](windows/static/project_file.js#L28) | NOT TESTED | PASS | Final e2e_project_file: first click preserved both records; confirmed removal cleared the association while retaining shared bytes. |
| draw | href=/api/attachment/${encodeURIComponent(d.attachment.id)}?download=1 | [windows/static/project_file.js:28](windows/static/project_file.js#L28) | NOT TESTED | NOT TESTED | — |
| draw | value= | [windows/static/project_file.js:29](windows/static/project_file.js#L29) | NOT TESTED | NOT TESTED | — |
| draw | value=${esc(b.id)} | [windows/static/project_file.js:29](windows/static/project_file.js#L29) | NOT TESTED | NOT TESTED | — |
| confirmSheet | Cancel | [android/src/main.js:25](android/src/main.js#L25) | NOT TESTED | NOT TESTED | — |
| confirmSheet | #cfYes | [android/src/main.js:25](android/src/main.js#L25) | PASS | PASS | Android screens.mjs 15/15 in Edge at 360 px using simulated native plugins. Native performance and permissions remain separate gates. |
| render | #rh | [android/src/main.js:27](android/src/main.js#L27) | NOT TESTED | NOT TESTED | — |
| barHtml | data-go=settings | [android/src/main.js:39](android/src/main.js#L39) | NOT TESTED | NOT TESTED | — |
| barHtml | #syncBtn | [android/src/main.js:50](android/src/main.js#L50) | PASS | PASS | Android screens.mjs 15/15 in Edge at 360 px using simulated native plugins. Native performance and permissions remain separate gates. |
| barHtml | #epochOk | [android/src/main.js:51](android/src/main.js#L51) | NOT TESTED | NOT TESTED | — |
| Home | #hSet | [android/src/main.js:66](android/src/main.js#L66) | PASS | PASS | Android screens.mjs 15/15 in Edge at 360 px using simulated native plugins. Native performance and permissions remain separate gates. |
| Home | data-l=${esc(l.id)} | [android/src/main.js:68](android/src/main.js#L68) | NOT TESTED | NOT TESTED | — |
| Ledger | #lBack | [android/src/main.js:103](android/src/main.js#L103) | PASS | PASS | Android screens.mjs 15/15 in Edge at 360 px using simulated native plugins. Native performance and permissions remain separate gates. |
| Ledger | #lQ | [android/src/main.js:109](android/src/main.js#L109) | NOT TESTED | NOT TESTED | — |
| Ledger | #lOrder | [android/src/main.js:110](android/src/main.js#L110) | NOT TESTED | NOT TESTED | — |
| Ledger | value=date | [android/src/main.js:110](android/src/main.js#L110) | NOT TESTED | NOT TESTED | — |
| Ledger | value=recent | [android/src/main.js:110](android/src/main.js#L110) | NOT TESTED | NOT TESTED | — |
| Ledger | #lAdded | [android/src/main.js:111](android/src/main.js#L111) | NOT TESTED | NOT TESTED | — |
| Ledger | value=${value} | [android/src/main.js:111](android/src/main.js#L111) | NOT TESTED | NOT TESTED | — |
| Ledger | #lClear | [android/src/main.js:112](android/src/main.js#L112) | NOT TESTED | NOT TESTED | — |
| Ledger | #lDocs | [android/src/main.js:113](android/src/main.js#L113) | NOT TESTED | NOT TESTED | — |
| Ledger | #lMore | [android/src/main.js:114](android/src/main.js#L114) | NOT TESTED | NOT TESTED | — |
| Ledger | #lReceipt | [android/src/main.js:115](android/src/main.js#L115) | NOT TESTED | NOT TESTED | — |
| Ledger | #lAdd | [android/src/main.js:115](android/src/main.js#L115) | PASS | PASS | Android screens.mjs 15/15 in Edge at 360 px using simulated native plugins. Native performance and permissions remain separate gates. |
| rowHtml | data-e=${esc(r.id)} | [android/src/main.js:138](android/src/main.js#L138) | NOT TESTED | NOT TESTED | — |
| openComputerFiles | data-file-index=${i} | [android/src/main.js:166](android/src/main.js#L166) | NOT TESTED | NOT TESTED | — |
| openComputerFiles | Close | [android/src/main.js:166](android/src/main.js#L166) | NOT TESTED | NOT TESTED | — |
| detail | #dPcFiles | [android/src/main.js:211](android/src/main.js#L211) | NOT TESTED | NOT TESTED | — |
| detail | data-local-receipt=${i} | [android/src/main.js:212](android/src/main.js#L212) | NOT TESTED | NOT TESTED | — |
| detail | #dAddPhoto | [android/src/main.js:215](android/src/main.js#L215) | NOT TESTED | NOT TESTED | — |
| detail | #dAddFile | [android/src/main.js:215](android/src/main.js#L215) | NOT TESTED | NOT TESTED | — |
| detail | #dDiscardEdit | [android/src/main.js:216](android/src/main.js#L216) | NOT TESTED | NOT TESTED | — |
| detail | #dCommittedEdit | [android/src/main.js:217](android/src/main.js#L217) | NOT TESTED | NOT TESTED | — |
| detail | #dEdit | [android/src/main.js:218](android/src/main.js#L218) | PASS | PASS | Android screens.mjs 15/15 in Edge at 360 px using simulated native plugins. Native performance and permissions remain separate gates. |
| detail | #dDel | [android/src/main.js:218](android/src/main.js#L218) | PASS | PASS | Android screens.mjs 15/15 in Edge at 360 px using simulated native plugins. Native performance and permissions remain separate gates. |
| detail | #dV | [android/src/main.js:219](android/src/main.js#L219) | PASS | PASS | Android screens.mjs 15/15 in Edge at 360 px using simulated native plugins. Native performance and permissions remain separate gates. |
| detail | #dResend | [android/src/main.js:220](android/src/main.js#L220) | NOT TESTED | NOT TESTED | — |
| detail | #dDiscard | [android/src/main.js:220](android/src/main.js#L220) | NOT TESTED | NOT TESTED | — |
| detail | Close | [android/src/main.js:221](android/src/main.js#L221) | NOT TESTED | NOT TESTED | — |
| detail | #vIn | [android/src/main.js:261](android/src/main.js#L261) | PASS | PASS | Android screens.mjs 15/15 in Edge at 360 px using simulated native plugins. Native performance and permissions remain separate gates. |
| detail | data-v=${esc(x)} | [android/src/main.js:262](android/src/main.js#L262) | NOT TESTED | NOT TESTED | — |
| detail | Cancel | [android/src/main.js:263](android/src/main.js#L263) | NOT TESTED | NOT TESTED | — |
| detail | #vOk | [android/src/main.js:263](android/src/main.js#L263) | PASS | PASS | Android screens.mjs 15/15 in Edge at 360 px using simulated native plugins. Native performance and permissions remain separate gates. |
| blank | data-rm=${i} | [android/src/main.js:281](android/src/main.js#L281) | NOT TESTED | NOT TESTED | — |
| blank | #d${i} | [android/src/main.js:282](android/src/main.js#L282) | NOT TESTED | NOT TESTED | — |
| blank | #c${i} | [android/src/main.js:283](android/src/main.js#L283) | NOT TESTED | NOT TESTED | — |
| blank | ${esc(c)} | [android/src/main.js:283](android/src/main.js#L283) | NOT TESTED | NOT TESTED | — |
| blank | #s${i} | [android/src/main.js:284](android/src/main.js#L284) | NOT TESTED | NOT TESTED | — |
| blank | value= | [android/src/main.js:284](android/src/main.js#L284) | NOT TESTED | NOT TESTED | — |
| blank | #q${i} | [android/src/main.js:285](android/src/main.js#L285) | NOT TESTED | NOT TESTED | — |
| blank | #u${i} | [android/src/main.js:286](android/src/main.js#L286) | NOT TESTED | NOT TESTED | — |
| blank | #r${i} | [android/src/main.js:287](android/src/main.js#L287) | NOT TESTED | NOT TESTED | — |
| blank | #basis${i} | [android/src/main.js:287](android/src/main.js#L287) | NOT TESTED | NOT TESTED | — |
| blank | #a${i} | [android/src/main.js:288](android/src/main.js#L288) | NOT TESTED | NOT TESTED | — |
| blank | data-dir=expense | [android/src/main.js:289](android/src/main.js#L289) | NOT TESTED | NOT TESTED | — |
| blank | data-dir=adjustment | [android/src/main.js:289](android/src/main.js#L289) | NOT TESTED | NOT TESTED | — |
| blank | #eBack | [android/src/main.js:291](android/src/main.js#L291) | PASS | PASS | Android screens.mjs 15/15 in Edge at 360 px using simulated native plugins. Native performance and permissions remain separate gates. |
| blank | value=${esc(s.description)} | [android/src/main.js:292](android/src/main.js#L292) | NOT TESTED | NOT TESTED | — |
| blank | #eDate | [android/src/main.js:293](android/src/main.js#L293) | NOT TESTED | NOT TESTED | — |
| blank | #eV | [android/src/main.js:294](android/src/main.js#L294) | NOT TESTED | NOT TESTED | — |
| blank | data-v=${esc(x)} | [android/src/main.js:295](android/src/main.js#L295) | NOT TESTED | NOT TESTED | — |
| blank | data-v=${esc(lastV)} | [android/src/main.js:295](android/src/main.js#L295) | NOT TESTED | NOT TESTED | — |
| blank | data-v= | [android/src/main.js:295](android/src/main.js#L295) | NOT TESTED | NOT TESTED | — |
| blank | #eAddLine | [android/src/main.js:298](android/src/main.js#L298) | PASS | PASS | Android screens.mjs 15/15 in Edge at 360 px using simulated native plugins. Native performance and permissions remain separate gates. |
| blank | data-rf=${i} | [android/src/main.js:299](android/src/main.js#L299) | NOT TESTED | NOT TESTED | — |
| blank | #eCam | [android/src/main.js:300](android/src/main.js#L300) | NOT TESTED | NOT TESTED | — |
| blank | #eFile | [android/src/main.js:300](android/src/main.js#L300) | NOT TESTED | NOT TESTED | — |
| blank | #eSave | [android/src/main.js:302](android/src/main.js#L302) | PASS | PASS | Android screens.mjs 15/15 in Edge at 360 px using simulated native plugins. Native performance and permissions remain separate gates. |
| Settings | #sBack | [android/src/main.js:345](android/src/main.js#L345) | NOT TESTED | NOT TESTED | — |
| Settings | #sScan | [android/src/main.js:348](android/src/main.js#L348) | PASS | PASS | Android screens.mjs 15/15 in Edge at 360 px using simulated native plugins. Native performance and permissions remain separate gates. |
| Settings | #sPin | [android/src/main.js:348](android/src/main.js#L348) | PASS | PASS | Android screens.mjs 15/15 in Edge at 360 px using simulated native plugins. Native performance and permissions remain separate gates. |
| Settings | #sRelay | [android/src/main.js:349](android/src/main.js#L349) | NOT TESTED | NOT TESTED | — |
| Settings | #uFile | [android/src/main.js:352](android/src/main.js#L352) | NOT TESTED | NOT TESTED | — |
| Settings | #uPc | [android/src/main.js:352](android/src/main.js#L352) | PASS | PASS | Android screens.mjs 15/15 in Edge at 360 px using simulated native plugins. Native performance and permissions remain separate gates. |
| Settings | #uOnline | [android/src/main.js:353](android/src/main.js#L353) | NOT TESTED | NOT TESTED | — |
| Settings | #uFeed | [android/src/main.js:353](android/src/main.js#L353) | NOT TESTED | NOT TESTED | — |
| Settings | #relayForm | [android/src/main.js:357](android/src/main.js#L357) | NOT TESTED | NOT TESTED | — |
| Settings | #relayUrl | [android/src/main.js:358](android/src/main.js#L358) | NOT TESTED | NOT TESTED | — |
| Settings | #relayPc | [android/src/main.js:359](android/src/main.js#L359) | NOT TESTED | NOT TESTED | — |
| Settings | #relayToken | [android/src/main.js:360](android/src/main.js#L360) | NOT TESTED | NOT TESTED | — |
| Settings | Save | [android/src/main.js:361](android/src/main.js#L361) | NOT TESTED | NOT TESTED | — |
| Settings | #relayDisable | [android/src/main.js:362](android/src/main.js#L362) | NOT TESTED | NOT TESTED | — |
| Settings | Cancel | [android/src/main.js:363](android/src/main.js#L363) | NOT TESTED | NOT TESTED | — |
| Settings | Close | [android/src/main.js:388](android/src/main.js#L388) | NOT TESTED | NOT TESTED | — |
| Settings | #sTryPin | [android/src/main.js:388](android/src/main.js#L388) | NOT TESTED | NOT TESTED | — |
| Settings | #sAltScan | [android/src/main.js:388](android/src/main.js#L388) | PASS | PASS | Android screens.mjs 15/15 in Edge at 360 px using simulated native plugins. Native performance and permissions remain separate gates. |
| Settings | &lt;label for="pT"&gt;Six-digit PIN | [android/src/main.js:395](android/src/main.js#L395) | NOT TESTED | NOT TESTED | — |
| Settings | #pT | [android/src/main.js:395](android/src/main.js#L395) | PASS | PASS | Android screens.mjs 15/15 in Edge at 360 px using simulated native plugins. Native performance and permissions remain separate gates. |
| Settings | #pOk | [android/src/main.js:395](android/src/main.js#L395) | PASS | PASS | Android screens.mjs 15/15 in Edge at 360 px using simulated native plugins. Native performance and permissions remain separate gates. |
| Settings | #pConfirm | [android/src/main.js:406](android/src/main.js#L406) | PASS | PASS | Android screens.mjs 15/15 in Edge at 360 px using simulated native plugins. Native performance and permissions remain separate gates. |
| Settings | #uAddress | [android/src/main.js:424](android/src/main.js#L424) | NOT TESTED | NOT TESTED | — |
| Settings | #uSaveFeed | [android/src/main.js:424](android/src/main.js#L424) | NOT TESTED | NOT TESTED | — |
| offerUpdate | Not now | [android/src/main.js:468](android/src/main.js#L468) | NOT TESTED | NOT TESTED | — |
| offerUpdate | #uGo | [android/src/main.js:468](android/src/main.js#L468) | NOT TESTED | NOT TESTED | — |
| index | #pick | [android/www/index.html:14](android/www/index.html#L14) | NOT TESTED | NOT TESTED | — |
| index | #pickZip | [android/www/index.html:15](android/www/index.html#L15) | NOT TESTED | NOT TESTED | — |
| index | value=1 | [android/www/index.html:17](android/www/index.html#L17) | NOT TESTED | NOT TESTED | — |
| index | value=10 | [android/www/index.html:17](android/www/index.html#L17) | NOT TESTED | NOT TESTED | — |
| index | value=100 | [android/www/index.html:17](android/www/index.html#L17) | NOT TESTED | NOT TESTED | — |
| index | value=1000 | [android/www/index.html:17](android/www/index.html#L17) | NOT TESTED | NOT TESTED | — |

[Machine-readable controls, source handlers and states](UI_FEATURE_PARITY_MATRIX.json)
