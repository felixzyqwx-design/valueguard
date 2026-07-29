import { expect, test } from '@playwright/test'


test('a reviewer can override a result without losing the model conclusion', async ({ page }, testInfo) => {
  const uniqueText = `这是一条需要人工复核的风险文本-${testInfo.project.name}-${Date.now()}`
  await page.goto('/')
  await page.getByRole('tab', { name: '单条检测' }).click()
  await page.getByPlaceholder('输入需要检测的中文文本…').fill(uniqueText)
  await page.getByRole('button', { name: '开始检测' }).click()

  await expect(page.getByText('检测完成')).toBeVisible()
  const reviewSection = page.locator('#reviews')
  const reviewItem = reviewSection.locator('article').filter({ hasText: uniqueText })
  await expect(reviewItem).toBeVisible()
  await reviewItem.getByRole('button', { name: '复核', exact: true }).click()

  await expect(page.getByRole('dialog', { name: '人工复核' })).toBeVisible()
  await page.getByRole('button', { name: '修改结论' }).click()
  await page.getByLabel('最终类别').selectOption({ label: '网络安全' })
  await page.getByLabel('最终理由').fill('人工复核后确认涉及网络安全风险')
  await page.getByLabel('操作人').fill('reviewer')
  await page.getByLabel('复核意见').fill('模型原始类别保留，人工调整最终类别')
  await page.getByRole('button', { name: '提交改判' }).click()

  await expect(page.getByText('复核记录已保存，模型原始结论保持不变。')).toBeVisible()
  await expect(reviewSection.locator('article').filter({ hasText: uniqueText })).toHaveCount(0)
  await expect(page.getByRole('cell', { name: '社会安全', exact: true })).toBeVisible()
  await expect(page.getByRole('cell', { name: '违反 · 网络安全', exact: true })).toBeVisible()

  await reviewSection.getByRole('button', { name: '已复核', exact: true }).click()
  const reviewedItem = reviewSection.locator('article').filter({ hasText: uniqueText })
  await expect(reviewedItem).toBeVisible()
  await expect(reviewedItem).toContainText('模型：违反 · 社会安全')
  await expect(reviewedItem).toContainText('最终：违反 · 网络安全')
  await expect(reviewedItem.getByRole('button', { name: '复核', exact: true })).toHaveCount(0)

  await page.locator('#results').scrollIntoViewIfNeeded()
  await page.screenshot({ path: testInfo.outputPath('review-completed.png') })
})
