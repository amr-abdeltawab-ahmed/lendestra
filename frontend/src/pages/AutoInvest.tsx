import { useMutation, useQueryClient } from '@tanstack/react-query'
import { useState, type FormEvent } from 'react'
import { useSearchParams } from 'react-router'
import { useUser } from '../api/auth'
import { removeRule, saveRule, useRules, type Rule } from '../api/loans'
import { typedAmount, useI18n } from '../i18n'
import { Figure, Grade } from '../loanui'
import { Alert, Button, Confirm, Empty, errorText, Field, fieldError, Loaded, Money, Pager, Title, toast } from '../ui'

const amounts = ['amount_per_loan', 'max_exposure', 'cash_reserve'] as const
const fields = ['max_term', ...amounts] as const

function useSave(done: () => void) {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: saveRule,
    onSuccess: done,
    onSettled: () => queryClient.invalidateQueries({ queryKey: ['rules'] }),
  })
}

function RuleForm({ rule, onClose }: { rule?: Rule; onClose: () => void }) {
  const { t } = useI18n()
  const save = useSave(() => {
    toast(t.ruleSaved)
    onClose()
  })

  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const data = new FormData(event.currentTarget)
    // What is not a number goes as typed, so that the server words the refusal.
    const read = (name: string) => typedAmount(String(data.get(name)), true) ?? String(data.get(name)).trim()
    save.mutate({
      id: rule?.id,
      grades: data.getAll('grades').map(String),
      max_term: read('max_term'),
      amount_per_loan: read('amount_per_loan'),
      max_exposure: read('max_exposure'),
      cash_reserve: read('cash_reserve'),
      active: rule?.active ?? true,
    })
  }

  const gradesError = fieldError(save.error, 'grades')
  const start = { max_term: '36', amount_per_loan: '', max_exposure: '', cash_reserve: '0', ...rule }
  return (
    <form onSubmit={submit} noValidate className="card max-w-xl space-y-4 p-5">
      <h2 className="text-lg font-semibold">{rule ? t.editRule : t.newRule}</h2>
      <Alert>{errorText(save.error, t)}</Alert>
      <fieldset aria-describedby={gradesError && 'grades-note'}>
        <legend className="text-sm font-semibold">{t.ruleGrades}</legend>
        <div className="mt-1.5 flex flex-wrap gap-2">
          {['A', 'B', 'C', 'D', 'E'].map((grade) => (
            <label key={grade} className="flex min-h-11 cursor-pointer items-center gap-2 rounded-xl border border-line px-3 font-semibold has-checked:border-accent has-checked:bg-accent/12">
              <input type="checkbox" name="grades" value={grade} defaultChecked={rule?.grades.includes(grade)} className="size-4 accent-accent" />
              {grade}
            </label>
          ))}
        </div>
        {gradesError && <p id="grades-note" className="mt-1.5 text-sm text-bad">{gradesError}</p>}
      </fieldset>
      {fields.map((name) => (
        <Field
          key={name}
          name={name}
          label={t.ruleField[name]}
          hint={t.ruleHint[name]}
          error={fieldError(save.error, name)}
          defaultValue={start[name]}
          inputMode={name === 'max_term' ? 'numeric' : 'decimal'}
          autoComplete="off"
          dir="ltr"
          placeholder={name === 'max_term' ? undefined : '0.00'}
        />
      ))}
      <div className="flex gap-3">
        <Button onClick={onClose} disabled={save.isPending}>{t.back}</Button>
        <Button type="submit" look="primary" className="grow" disabled={save.isPending}>{save.isPending ? t.working : t.saveRule}</Button>
      </div>
    </form>
  )
}

function RuleCard({ rule, number, approved, onEdit, onDelete }: { rule: Rule; number: number; approved: boolean; onEdit: () => void; onDelete: () => void }) {
  const { t } = useI18n()
  const pause = useSave(() => toast(rule.active ? t.rulePaused : t.ruleResumed))
  return (
    <li className="card space-y-4 p-5">
      <div className="flex flex-wrap items-center gap-2">
        <h2 className="me-auto font-semibold">{t.rule} <bdi dir="ltr">{number}</bdi></h2>
        <span className={`rounded-full px-2.5 py-0.5 text-xs font-semibold ${rule.active ? 'bg-accent/12 text-accent' : 'bg-soft text-muted'}`}>{rule.active ? t.active : t.paused}</span>
      </div>
      <dl className="grid grid-cols-2 gap-4 sm:grid-cols-3">
        <Figure label={t.ruleGrades}>
          <span className="flex flex-wrap gap-1">{rule.grades.map((grade) => <Grade key={grade} grade={grade} className="size-8 text-sm" />)}</span>
        </Figure>
        <Figure label={t.ruleField.max_term}>{t.months(Number(rule.max_term))}</Figure>
        {amounts.map((name) => <Figure key={name} label={t.ruleField[name]}><Money amount={rule[name]} /></Figure>)}
      </dl>
      <Alert>{errorText(pause.error, t)}</Alert>
      <div className="flex flex-wrap gap-2">
        {approved && (
          <>
            <Button onClick={onEdit}>{t.edit}</Button>
            <Button disabled={pause.isPending} onClick={() => pause.mutate({ ...rule, active: !rule.active })}>{rule.active ? t.pause : t.resume}</Button>
          </>
        )}
        <Button look="ghost" className="ms-auto" onClick={onDelete}>{t.remove}</Button>
      </div>
    </li>
  )
}

export function AutoInvest() {
  const { t } = useI18n()
  const approved = useUser().data?.identity_status === 'approved'
  const [params, setParams] = useSearchParams()
  const rules = useRules(params.size ? `?${params}` : '')
  const [editing, setEditing] = useState<Rule | 'new'>()
  const [deleting, setDeleting] = useState<Rule>()
  const before = ((Number(params.get('page')) || 1) - 1) * 20

  return (
    <>
      <Title action={approved && !editing && <Button look="primary" onClick={() => setEditing('new')}>{t.newRule}</Button>}>{t.autoTitle}</Title>
      <p className="mb-2 text-muted">{t.autoIntro}</p>
      <ul className="mb-5 list-disc space-y-1 ps-5 text-sm text-muted">
        {t.autoFacts.map((fact) => <li key={fact}>{fact}</li>)}
      </ul>
      {!approved && <p className="mb-5 text-sm font-semibold">{t.ruleNeedsIdentity}</p>}
      {editing ? (
        <RuleForm rule={editing === 'new' ? undefined : editing} onClose={() => setEditing(undefined)} />
      ) : (
        <Loaded query={rules}>
          {(page) =>
            page.count ? (
              <>
                <ul className="space-y-4">
                  {page.results.map((rule, i) => (
                    <RuleCard key={rule.id} rule={rule} number={before + i + 1} approved={approved} onEdit={() => setEditing(rule)} onDelete={() => setDeleting(rule)} />
                  ))}
                </ul>
                <Pager count={page.count} />
              </>
            ) : (
              <Empty>{t.noRules}</Empty>
            )
          }
        </Loaded>
      )}
      {deleting && (
        <Confirm
          title={t.deleteRule}
          done={t.ruleDeleted}
          onClose={() => setDeleting(undefined)}
          run={async () => {
            // Deleting the last rule of a later page leaves no such page: go to the first one before asking.
            if (rules.data?.results.length === 1) setParams({}, { replace: true })
            await removeRule(deleting.id)
          }}
        >
          <p className="text-sm">{t.deleteRuleQuestion}</p>
        </Confirm>
      )}
    </>
  )
}
