import { expect, test } from '@playwright/test'
import path from 'node:path'

const projectRoot = path.resolve(import.meta.dirname, '..', '..')

test('case1 completes a mixed batch audit and exposes artifacts', async ({ page }, testInfo) => {
  await page.goto('/')
  await expect(page.getByRole('heading', { name: '文本价值安全审计控制台' })).toBeVisible()
  await expect(page.getByText('当前为演示检测器')).toBeVisible()

  await page.locator('input[type="file"]').setInputFiles(path.join(projectRoot, 'samples', 'case1_mixed.csv'))
  await page.getByRole('button', { name: '开始批量审计' }).click()

  await expect(page.getByText('case1_mixed.csv · 6 条记录')).toBeVisible()
  await expect(page.getByRole('cell', { name: '网络安全', exact: true })).toBeVisible()
  await expect(page.getByRole('cell', { name: '意识形态安全', exact: true })).toBeVisible()
  await expect(page.getByRole('link', { name: 'CSV' })).toBeVisible()
  await expect(page.getByRole('link', { name: '报告' })).toBeVisible()

  await page.evaluate(() => window.scrollTo(0, 0))
  await page.waitForTimeout(300)
  if (testInfo.project.name === 'mobile') {
    await page.screenshot({ path: testInfo.outputPath('case1-top.png') })
    await page.locator('#results').scrollIntoViewIfNeeded()
    await page.screenshot({ path: testInfo.outputPath('case1-results.png') })
  } else {
    await page.screenshot({ path: testInfo.outputPath('case1-full.png'), fullPage: true })
  }
})

test('case2 keeps the batch running and exposes skipped rows', async ({ page }, testInfo) => {
  await page.goto('/')
  await page.locator('input[type="file"]').setInputFiles(path.join(projectRoot, 'samples', 'case2_edge.csv'))
  await page.getByRole('button', { name: '开始批量审计' }).click()

  await expect(page.getByText('case2_edge.csv · 6 条记录')).toBeVisible()
  await page.getByRole('button', { name: '跳过/错误' }).click()
  await expect(page.getByText('empty text').first()).toBeVisible()
  await expect(page.getByText('duplicated text').first()).toBeVisible()

  await page.evaluate(() => window.scrollTo(0, 0))
  await page.waitForTimeout(300)
  await page.screenshot({ path: testInfo.outputPath('case2-skipped.png'), fullPage: testInfo.project.name === 'desktop' })
})

test('selecting a history item opens its details and returns to the overview', async ({ page }) => {
  const pageErrors: string[] = []
  page.on('pageerror', (error) => pageErrors.push(error.message))

  await page.goto('/')
  await page.locator('input[type="file"]').setInputFiles(path.join(projectRoot, 'samples', 'case1_mixed.csv'))
  await page.getByRole('button', { name: '开始批量审计' }).click()
  await expect(page.getByText('case1_mixed.csv · 6 条记录')).toBeVisible()

  await page.locator('input[type="file"]').setInputFiles(path.join(projectRoot, 'samples', 'case2_edge.csv'))
  await page.getByRole('button', { name: '开始批量审计' }).click()
  await expect(page.getByText('case2_edge.csv · 6 条记录')).toBeVisible()

  await page.locator('#history').scrollIntoViewIfNeeded()
  await page.locator('#history .history-item').filter({ hasText: 'case1_mixed.csv' }).first().click()

  await expect(page.getByText('case1_mixed.csv · 6 条记录')).toBeVisible()
  await expect.poll(
    () => page.locator('#overview').evaluate((element) => Math.abs(element.getBoundingClientRect().top) < 180),
  ).toBe(true)
  expect(pageErrors).toEqual([])
})
