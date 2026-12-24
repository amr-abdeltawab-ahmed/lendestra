import { useI18n } from '../i18n'
import { ButtonLink, Empty } from '../ui'

export function NotFound() {
  const { t } = useI18n()
  return (
    <div className="mx-auto max-w-lg p-4">
      <Empty action={<ButtonLink to="/">{t.home}</ButtonLink>}>{t.notFound}</Empty>
    </div>
  )
}
