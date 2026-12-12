import { zodResolver } from "@hookform/resolvers/zod"
import { useMutation, useQueryClient } from "@tanstack/react-query"
import { Hash } from "lucide-react"
import { useState } from "react"
import { useForm } from "react-hook-form"
import { useTranslation } from "react-i18next"
import { z } from "zod"

import { type PositionPublic, PositionsService } from "@/client"
import { normalizedCodeLength } from "@/components/Administrative/companyCode"
import { Button } from "@/components/ui/button"
import {
  Dialog,
  DialogClose,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog"
import { DropdownMenuItem } from "@/components/ui/dropdown-menu"
import {
  Form,
  FormControl,
  FormDescription,
  FormField,
  FormItem,
  FormLabel,
  FormMessage,
} from "@/components/ui/form"
import { Input } from "@/components/ui/input"
import { LoadingButton } from "@/components/ui/loading-button"
import useCustomToast from "@/hooks/useCustomToast"
import { handleError } from "@/utils"

import { invalidatePositionQueries } from "./positionQueries"

interface CorrectPositionCodeProps {
  position: PositionPublic
  onClose: () => void
}

export default function CorrectPositionCode({
  position,
  onClose,
}: CorrectPositionCodeProps) {
  const [isOpen, setIsOpen] = useState(false)
  const queryClient = useQueryClient()
  const { showSuccessToast, showErrorToast } = useCustomToast()
  const { t } = useTranslation()
  const formSchema = z.object({
    code: z
      .string()
      .refine((value) => normalizedCodeLength(value) > 0, {
        message: t("positions.form.codeRequired"),
      })
      .refine((value) => normalizedCodeLength(value) <= 100, {
        message: t("positions.form.codeMaxLength"),
      }),
  })
  type FormData = z.infer<typeof formSchema>
  const form = useForm<FormData>({
    resolver: zodResolver(formSchema),
    mode: "onBlur",
    defaultValues: { code: position.code },
  })

  const mutation = useMutation({
    mutationFn: (data: FormData) =>
      PositionsService.correctPositionCode({
        path: { position_id: position.id },
        body: { code: data.code, version: position.version },
      }),
    onSuccess: async () => {
      await invalidatePositionQueries(
        queryClient,
        position.company_id,
        position.id,
      )
      showSuccessToast(t("positions.correctCode.toast"), {
        testId: "position-code-corrected-toast",
      })
      setIsOpen(false)
      onClose()
    },
    onError: async (error) => {
      await invalidatePositionQueries(
        queryClient,
        position.company_id,
        position.id,
      )
      handleError.call(showErrorToast, error)
    },
  })

  const onOpenChange = (open: boolean) => {
    setIsOpen(open)
    if (open) form.reset({ code: position.code })
    else onClose()
  }

  return (
    <Dialog open={isOpen} onOpenChange={onOpenChange}>
      <DropdownMenuItem
        data-testid="correct-position-code"
        onSelect={(event) => event.preventDefault()}
        onClick={() => onOpenChange(true)}
      >
        <Hash />
        {t("positions.correctCode.title")}
      </DropdownMenuItem>
      <DialogContent className="sm:max-w-md">
        <DialogHeader>
          <DialogTitle>{t("positions.correctCode.title")}</DialogTitle>
          <DialogDescription>
            {t("positions.correctCode.description")}
          </DialogDescription>
        </DialogHeader>
        <Form {...form}>
          <form onSubmit={form.handleSubmit((data) => mutation.mutate(data))}>
            <div className="grid gap-4 py-4">
              <FormField
                control={form.control}
                name="code"
                render={({ field }) => (
                  <FormItem>
                    <FormLabel>
                      {t("positions.form.codeLabel")}{" "}
                      <span className="text-destructive">*</span>
                    </FormLabel>
                    <FormControl>
                      <Input
                        {...field}
                        required
                        data-testid="position-code-correction-input"
                        aria-label={t("positions.form.codeLabel")}
                        placeholder={t("positions.form.codePlaceholder")}
                      />
                    </FormControl>
                    <FormDescription>
                      {t("positions.correctCode.fieldDescription")}
                    </FormDescription>
                    <FormMessage />
                  </FormItem>
                )}
              />
            </div>
            <DialogFooter>
              <DialogClose asChild>
                <Button
                  type="button"
                  variant="outline"
                  data-testid="cancel-correct-position-code"
                  disabled={mutation.isPending}
                >
                  {t("positions.form.cancel")}
                </Button>
              </DialogClose>
              <LoadingButton
                type="submit"
                data-testid="save-position-code"
                loading={mutation.isPending}
              >
                {t("positions.correctCode.confirm")}
              </LoadingButton>
            </DialogFooter>
          </form>
        </Form>
      </DialogContent>
    </Dialog>
  )
}
