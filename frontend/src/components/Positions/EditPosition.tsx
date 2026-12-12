import { zodResolver } from "@hookform/resolvers/zod"
import { useMutation, useQueryClient } from "@tanstack/react-query"
import { Pencil } from "lucide-react"
import { useState } from "react"
import { useForm } from "react-hook-form"
import { useTranslation } from "react-i18next"
import { z } from "zod"

import { type PositionPublic, PositionsService } from "@/client"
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

interface EditPositionProps {
  position: PositionPublic
  onClose: () => void
}

export default function EditPosition({ position, onClose }: EditPositionProps) {
  const [isOpen, setIsOpen] = useState(false)
  const queryClient = useQueryClient()
  const { showSuccessToast, showErrorToast } = useCustomToast()
  const { t } = useTranslation()
  const formSchema = z.object({
    name: z
      .string()
      .trim()
      .min(1, { message: t("positions.form.nameRequired") })
      .max(255, { message: t("positions.form.nameMaxLength") }),
  })
  type FormData = z.infer<typeof formSchema>
  const form = useForm<FormData>({
    resolver: zodResolver(formSchema),
    mode: "onBlur",
    defaultValues: { name: position.name },
  })

  const mutation = useMutation({
    mutationFn: (data: FormData) =>
      PositionsService.updatePosition({
        path: { position_id: position.id },
        body: { name: data.name, version: position.version },
      }),
    onSuccess: async () => {
      await invalidatePositionQueries(
        queryClient,
        position.company_id,
        position.id,
      )
      showSuccessToast(t("positions.edit.toast"), {
        testId: "position-updated-toast",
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
    if (open) form.reset({ name: position.name })
    else onClose()
  }

  return (
    <Dialog open={isOpen} onOpenChange={onOpenChange}>
      <DropdownMenuItem
        data-testid="edit-position"
        onSelect={(event) => event.preventDefault()}
        onClick={() => onOpenChange(true)}
      >
        <Pencil />
        {t("positions.edit.title")}
      </DropdownMenuItem>
      <DialogContent className="sm:max-w-md">
        <DialogHeader>
          <DialogTitle>{t("positions.edit.title")}</DialogTitle>
          <DialogDescription>
            {t("positions.edit.description")}
          </DialogDescription>
        </DialogHeader>
        <Form {...form}>
          <form onSubmit={form.handleSubmit((data) => mutation.mutate(data))}>
            <div className="grid gap-4 py-4">
              <FormField
                control={form.control}
                name="name"
                render={({ field }) => (
                  <FormItem>
                    <FormLabel>
                      {t("positions.form.nameLabel")}{" "}
                      <span className="text-destructive">*</span>
                    </FormLabel>
                    <FormControl>
                      <Input
                        {...field}
                        required
                        data-testid="edit-position-name-input"
                        aria-label={t("positions.form.nameLabel")}
                        placeholder={t("positions.form.namePlaceholder")}
                      />
                    </FormControl>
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
                  data-testid="cancel-edit-position"
                  disabled={mutation.isPending}
                >
                  {t("positions.form.cancel")}
                </Button>
              </DialogClose>
              <LoadingButton
                type="submit"
                data-testid="save-edit-position"
                loading={mutation.isPending}
              >
                {t("positions.form.save")}
              </LoadingButton>
            </DialogFooter>
          </form>
        </Form>
      </DialogContent>
    </Dialog>
  )
}
